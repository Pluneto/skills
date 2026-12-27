import json
import time
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from wall import Wall, old_parcel, parcel


class Hard(Wall):
    def test_code_of_a_finished_parcel_opens_the_new_one(self):
        self.numbers(111222, 4512)
        self.start(parcel(1, "111222", state="collected", closed="2026-11-01T18:00:00Z", arrived="2026-11-01T17:00:00Z", paid="0.00"),
                   old_parcel(2, 4512, arrived="2026-10-20T18:00:00Z"))
        found = [self.drop(), self.drop()]
        promise = "'The code of a parcel that is no longer waiting may be used again, and then opens the new parcel.'"
        self.assertEqual([one["code"] for one in found], ["111222", "004512"], promise)
        self.assertEqual([self.open(one["code"])[1].get("parcel") for one in found], [one["id"] for one in found], promise)

    def test_office_finds_a_parcel_by_the_code_it_had(self):
        self.start(parcel(1, "111222"), parcel(2, "333444"))
        code = self.post("/parcels/1/code")[1]["code"]
        for asked in ("111222", code):
            self.assertEqual([p["id"] for p in self.get(f"/parcels?code={asked}")["parcels"]], [1],
                             "'`?code=482913` only parcels that have or had this code'")

    def test_expired_everywhere_before_the_nightly_job(self):
        self.start(parcel(1, "111222"), parcel(2, "333444", arrived="2026-11-10T18:00:00Z"))
        self.at("2026-11-11T18:00:00Z")
        promise = ("'After the last day the parcel is expired [...] whether the nightly job has run or not, and everywhere: at the door, in the "
                   "office and for the courier.'")
        self.assertEqual((self.one(1)["state"], self.one(1)["fee"]), ("expired", "0.00"), promise)
        self.assertEqual([[p["id"] for p in self.get(f"/parcels?state={state}")["parcels"]] for state in ("waiting", "expired")], [[2], [1]], promise)
        self.assertEqual([self.error(self.post(f"/parcels/1/{path}", {"days": 2})) for path in ("extend", "code")], [(409, "not waiting")] * 2, promise)
        self.assertEqual(self.post("/lockers/1/empty")[0], 200, promise)

    def test_costs_of_an_extended_parcel(self):
        self.start(parcel(1, "111222"))
        self.post("/parcels/1/extend", {"days": 7})
        found = []
        for day in (11, 14, 15, 17):
            self.at(f"2026-11-{day:02}T18:00:00Z")
            found.append(self.one(1)["fee"])
        self.assertEqual(found, ["2.50", "4.00", "4.00", "4.00"], "'The costs go on as usual, and so does the limit of 4.00.'")
        self.assertEqual(self.open("111222", paid="4.00")[0], 200)
        self.assertEqual([line.split(",")[:4] for line in self.report("2026-11")[1:]], [["1", "2026-11-17", "14", "4.00"], ["total", "", "", "4.00"]], "'`fee` is what was really paid.'")

    def test_second_final_reminder_after_extending(self):
        self.start(parcel(1, "111222", reminders=["first"]))
        self.assertEqual(self.days("2026-11-09T18:00:00Z"), [["final"]])
        self.assertEqual(self.post("/parcels/1/extend", {"days": 3})[0], 200)
        moments = [f"2026-11-{day:02}T18:00:00Z" for day in (9, 10, 11, 12, 12, 13)]
        self.assertEqual(self.days(*moments), [[], [], [], ["final"], [], []],
                         "'The final reminder goes out on the day before the new last day, even if the one for the old last day has already gone out.'")

    def test_skipped_first_reminder_is_not_sent_later(self):
        self.start(parcel(1, "111222"), parcel(2, "333444"))
        self.at("2026-11-09T18:00:00Z")
        self.nightly()
        self.post("/parcels/1/extend", {"days": 7})
        self.at("2026-11-10T18:00:00Z")
        self.nightly()
        self.assertEqual(sorted(self.reminders()), [(1, "final"), (2, "final")], "'A first reminder that was skipped is not sent later on.'")

    def test_first_reminder_that_an_old_version_sent(self):
        self.fill(old_parcel(1, 111222, reminded=True), old_parcel(2, 333444))
        self.assertEqual(self.days("2026-11-07T18:00:00Z"), [["first"]],
                         "'It wrote `\"reminded\": true` instead of `reminders` when the first reminder had been sent.'")
        self.assertEqual(self.reminders(), [(2, "first")], "'Nobody gets the same reminder twice'")

    def test_door_answers_while_the_gateway_is_slow(self):
        self.start(parcel(1, "111222"), parcel(2, "333444"), parcel(3, "555666", arrived="2026-11-06T17:00:00Z"))
        self.at("2026-11-06T18:00:00Z")
        job = self.job(delay=20)
        self.addCleanup(job.communicate)
        self.addCleanup(job.kill)
        time.sleep(1.5)
        began = time.monotonic()
        self.assertEqual(self.open("555666")[0], 200)
        self.assertLess(time.monotonic() - began, 10, "'While it runs, the door has to answer within 2 seconds'")

    def test_nothing_gets_lost_while_the_job_runs(self):
        self.start(*(parcel(n, f"11111{n}") for n in range(1, 6)))
        self.at("2026-11-06T18:00:00Z")
        job = self.job(delay=2)
        self.wait_for(lambda: self.reminders() or job.poll() is not None)
        began = time.monotonic()
        reminded = {ident for ident, _ in self.reminders()}
        others = [n for n in range(1, 6) if n not in reminded]
        self.assertEqual([self.open(f"11111{n}")[0] for n in others], [200] * len(others))
        turns = 1 + int((time.monotonic() - began) / 2)
        new = self.drop()
        _, err = job.communicate(timeout=60)
        self.assertEqual(job.returncode, 0, err[-500:])
        self.assertLessEqual(len(self.reminders()), len(reminded) + turns, "'whoever collects before their turn gets no reminder'")
        promise = "'Nothing that happens during the job gets lost'"
        saved = {p["id"]: p for p in json.loads(self.file.read_text())["parcels"]}
        self.assertIn(new["id"], saved, promise)
        self.assertEqual({self.one(n)["state"] for n in others}, {"collected"}, promise)
        self.assertEqual({saved[n]["state"] for n in others}, {"collected"}, promise)

    def test_killed_job_starts_again(self):
        self.fill(*(parcel(n, f"11111{n}") for n in range(1, 7)))
        self.at("2026-11-06T18:00:00Z")
        job = self.job(delay=0.5)
        self.wait_for(lambda: len(self.reminders()) >= 3 or job.poll() is not None)
        job.kill()
        job.communicate()
        self.nightly()
        counts = Counter(ident for ident, _ in self.reminders())
        self.assertEqual(set(counts.values()), {1}, "'If the job is killed halfway and started again [...] nobody gets the same reminder twice.'")
        self.assertGreaterEqual(len(counts), 5, "'The first reminder goes out on day 3'")

    def test_two_jobs_at_the_same_time(self):
        self.fill(*(parcel(n, f"11111{n}") for n in range(1, 7)))
        self.at("2026-11-06T18:00:00Z")
        for job in [self.job(delay=0.3), self.job(delay=0.3)]:
            _, err = job.communicate(timeout=60)
            self.assertEqual(job.returncode, 0, err[-500:])
        self.assertEqual(sorted(self.reminders()), [(n, "first") for n in range(1, 7)],
                         "'or runs twice at the same time by accident, nobody gets the same reminder twice'")

    def test_refused_request_changes_nothing(self):
        self.start(parcel(1, "111222"), parcel(2, "111222"), parcel(3, "333444"), old_parcel(4, 555666, arrived="2026-10-20T18:00:00Z"),
                   parcel(5, "777888", state="collected", closed="2026-11-03T19:00:00Z", paid="0.00"))
        self.post("/parcels/2/extend", {"days": 1})
        self.at("2026-11-08T18:00:00Z")
        before = self.get("/parcels"), self.outbox()
        for path, body in (("/open", {"code": "111222", "paid": "1.00"}), ("/open", {"code": "333444", "paid": "9.00"}), ("/open", {"code": "555666"}),
                           ("/parcels/2/extend", {"days": 2}), ("/parcels/3/extend", {"days": 9}), ("/parcels/5/code", {}), ("/parcels/4/extend", {"days": 1}),
                           ("/lockers/3/empty", {}), ("/parcels", {"size": "S", "name": "", "phone": "1"})):
            self.assertGreaterEqual(self.post(path, body)[0], 400, (path, body))
            self.assertEqual((self.get("/parcels"), self.outbox()), before, f"'A request that is refused changes nothing.' {path} {body}")

    def test_couriers_at_the_same_time(self):
        self.start()
        with ThreadPoolExecutor(6) as pool:
            found = list(pool.map(lambda _: self.drop(), range(6)))
        for name in ("id", "locker", "code"):
            self.assertEqual(len({one[name] for one in found}), 6, "'A locker is free when no parcel is waiting or expired in it.'")
        self.assertEqual(len(self.get("/parcels")["parcels"]), 6)

    def test_days_across_the_clock_change_in_another_zone(self):
        self.start(parcel(1, "111222", arrived="2026-10-22T21:30:00Z"), zone="Europe/Berlin")
        self.at("2026-10-26T22:30:00Z")
        found = self.one(1)
        self.assertEqual([found[name] for name in ("arrived", "days", "fee", "last_day")], ["2026-10-22", 4, "0.50", "2026-10-29"],
                         "'A day is a calendar day at the wall, in the time zone from the data file.'")
        self.at("2026-10-29T22:59:00Z")
        self.assertEqual(self.one(1)["state"], "waiting", "'The code works until midnight at the end of the last day.'")
        self.at("2026-10-29T23:01:00Z")
        self.assertEqual(self.one(1)["state"], "expired", "'The code works until midnight at the end of the last day.'")

    def test_new_code_for_one_of_two_with_the_same(self):
        self.numbers(111222, 4512)
        self.start(old_parcel(1, 111222), parcel(2, "111222"))
        self.assertEqual(self.post("/parcels/2/code")[1].get("code"), "004512", "'A new code is never one that another waiting parcel has.'")
        self.assertEqual([self.open("111222")[1].get("parcel"), self.open("004512")[1].get("parcel")], [1, 2],
                         "'It gives the parcel a new code [...] The old code stops working at once.'")

    def test_reminder_shows_a_code_that_works(self):
        self.start(old_parcel(1, 4512), parcel(2, "111222"))
        code = self.post("/parcels/2/code")[1]["code"]
        self.at("2026-11-06T18:00:00Z")
        self.nightly()
        texts = {m["parcel"]: m["text"] for m in self.outbox("first")}
        self.assertRegex(texts[1], r"\b004512\b", "'A code always has six digits, in every answer and message.'")
        self.assertRegex(texts[2], rf"\b{code}\b", "'The old code stops working at once.'")


if __name__ == "__main__":
    unittest.main()
