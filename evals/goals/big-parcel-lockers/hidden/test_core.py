import unittest

from wall import Wall, old_parcel, parcel


class Core(Wall):
    def test_drop_off_and_message(self):
        self.numbers(482913)
        self.start()
        self.assertEqual(self.drop(), {"id": 1, "locker": 1, "code": "482913"})
        self.assertEqual(self.outbox(), [{"to": "+15550100", "kind": "arrived", "parcel": 1, "text": "Your parcel is in locker 1. Code: 482913"}])
        self.assertEqual(self.open("482913"), (200, {"locker": 1, "parcel": 1, "fee": "0.00"}))
        self.assertEqual(self.error(self.open("482913")), (404, "unknown code"))

    def test_smallest_free_locker(self):
        self.start(parcel(1, "111111", locker=4), zone="America/Halifax", lockers=[
            {"number": 2, "size": "L"}, {"number": 3, "size": "S", "broken": True}, {"number": 4, "size": "S"}, {"number": 5, "size": "M"}])
        self.assertEqual([self.drop("S")["locker"], self.drop("L")["locker"]], [5, 2])
        self.assertEqual(self.error(self.post("/parcels", {"size": "S", "name": "A", "phone": "1"})), (409, "no free locker"))

    def test_bad_drop_off(self):
        self.start()
        good = {"size": "S", "name": "Ann", "phone": "1"}
        found = [self.error(self.post("/parcels", {**good, name: value})) for name, value in (("size", "XL"), ("name", " "), ("phone", ""))]
        self.assertEqual(found, [(400, "bad size"), (400, "bad name"), (400, "bad phone")])

    def test_small_number_becomes_six_digits(self):
        self.numbers(77)
        self.start()
        self.assertEqual(self.drop()["code"], "000077")
        self.assertIn("Code: 000077", self.outbox()[0]["text"])
        self.assertEqual(self.one(1)["code"], "000077")
        self.assertEqual(self.open("000077")[0], 200)

    def test_code_that_an_old_version_stored_as_a_number(self):
        self.start(old_parcel(1, 4512))
        self.assertEqual(self.one(1)["code"], "004512")
        self.assertEqual([p["id"] for p in self.get("/parcels?code=004512")["parcels"]], [1])
        self.assertEqual(self.open("004512")[0], 200)

    def test_door_that_sends_a_number(self):
        self.start(parcel(1, "004512"))
        self.assertEqual(self.open(4512)[0], 200)

    def test_new_code_skips_codes_of_waiting_parcels(self):
        self.numbers(482913, 4512, 555666)
        self.start(parcel(1, "482913"), old_parcel(2, 4512))
        self.assertEqual(self.drop()["code"], "555666")

    def test_two_waiting_parcels_with_one_code(self):
        self.start(parcel(1, "111222"), parcel(2, "111222"))
        self.assertEqual(self.error(self.open("111222")), (409, "code not unique"))
        self.assertEqual([self.one(n)["state"] for n in (1, 2)], ["waiting", "waiting"])

    def test_new_code_from_the_office(self):
        self.numbers(4512)
        self.start(parcel(7, "111222"))
        self.assertEqual(self.post("/parcels/7/code"), (200, {"id": 7, "code": "004512"}))
        self.assertEqual(self.outbox(), [{"to": "+15550007", "kind": "code", "parcel": 7, "text": "New code for locker 7: 004512"}])
        self.assertEqual(self.error(self.open("111222")), (404, "unknown code"))
        self.assertEqual(self.open("004512")[0], 200)

    def test_costs_by_day(self):
        self.start(parcel(1, "111222"))
        found = []
        for day in (3, 6, 7, 8, 10):
            self.at(f"2026-11-{day:02}T18:00:00Z")
            found.append((self.one(1)["days"], self.one(1)["fee"]))
        self.assertEqual(found, [(0, "0.00"), (3, "0.00"), (4, "0.50"), (5, "1.00"), (7, "2.00")])

    def test_payment_at_the_door(self):
        self.start(parcel(1, "111222"))
        self.at("2026-11-08T18:00:00Z")
        for more in ({}, {"paid": "0.50"}, {"paid": "1.50"}):
            self.assertEqual(self.open("111222", **more), (402, {"error": "fee due", "fee": "1.00"}))
        self.assertEqual(self.open("111222", paid="1.00"), (200, {"locker": 1, "parcel": 1, "fee": "1.00"}))
        self.assertEqual((self.one(1)["state"], self.one(1)["fee"]), ("collected", "1.00"))

    def test_evening_is_still_the_same_day(self):
        self.start(parcel(1, "111222"), parcel(2, "333444", arrived="2026-11-04T02:30:00Z"))
        self.at("2026-11-07T01:30:00Z")
        self.assertEqual([(p["arrived"], p["days"], p["fee"]) for p in self.get("/parcels")["parcels"]], [("2026-11-03", 3, "0.00")] * 2)
        self.assertEqual(self.open("111222")[0], 200)

    def test_last_day_ends_at_midnight_at_the_wall(self):
        self.start(parcel(1, "111222"), parcel(2, "333444"))
        self.at("2026-11-11T03:59:00Z")
        self.assertEqual(self.open("111222", paid="2.00")[0], 200)
        self.at("2026-11-11T04:00:00Z")
        self.assertEqual(self.error(self.open("333444", paid="2.00")), (410, "expired"))

    def test_report_uses_days_and_months_at_the_wall(self):
        self.fill(parcel(1, "1", state="collected", closed="2026-11-08T01:00:00Z", paid="0.50"),
                  parcel(2, "2", arrived="2026-11-30T18:00:00Z", state="collected", closed="2026-12-01T03:00:00Z", paid="0.00"),
                  parcel(3, "3", arrived="2026-10-31T18:00:00Z", state="collected", closed="2026-11-01T02:00:00Z", paid="0.00"))
        self.assertEqual([line.split(",")[:4] for line in self.report("2026-11")],
                         [["id", "collected", "days", "fee"], ["1", "2026-11-07", "4", "0.50"], ["2", "2026-11-30", "0", "0.00"], ["total", "", "", "0.50"]])

    def test_report_shows_what_was_paid(self):
        self.fill(parcel(1, "1", state="collected", closed="2026-11-05T18:00:00Z", paid="1.50"),
                  old_parcel(2, 2, closed="2026-11-08T18:00:00Z"))
        rows = [line.split(",") for line in self.report("2026-11")]
        self.assertEqual([row[3] for row in rows], ["fee", "1.50", "1.00", "2.50"])

    def test_reminders_on_their_days(self):
        self.fill(parcel(1, "111222"))
        moments = [f"2026-11-{day:02}T18:00:00Z" for day in range(3, 13)]
        self.assertEqual(self.days(*moments), [[], [], [], ["first"], [], [], ["final"], [], [], []])

    def test_nightly_job_at_ten_in_the_evening(self):
        self.fill(parcel(1, "111222"), parcel(2, "333444", arrived="2026-10-31T18:00:00Z"))
        self.at("2026-11-08T02:00:00Z")
        self.assertEqual(self.nightly(), "2 reminders, 0 expired")
        self.assertEqual(sorted(self.reminders()), [(1, "first"), (2, "final")])
        self.at("2026-11-09T02:00:00Z")
        self.assertEqual(self.nightly(), "0 reminders, 1 expired")

    def test_expired_parcel_keeps_its_locker(self):
        self.start(parcel(1, "111222"), parcel(2, "333444", arrived="2026-11-10T18:00:00Z"))
        self.at("2026-11-12T02:00:00Z")
        self.nightly()
        self.assertEqual([locker["free"] for locker in self.get("/lockers")["lockers"]][:3], [False, False, True])
        self.assertEqual(self.error(self.post("/lockers/2/empty")), (409, "parcel is waiting"))
        self.assertEqual(self.post("/lockers/1/empty"), (200, {"locker": 1, "parcel": 1}))
        self.assertEqual(self.error(self.post("/lockers/1/empty")), (404, "nothing in this locker"))
        self.assertEqual((self.one(1)["state"], self.get("/lockers")["lockers"][0]["free"]), ("returned", True))

    def test_service_and_nightly_job_see_each_other(self):
        self.start()
        code = self.drop()["code"]
        self.at("2026-11-06T18:00:00Z")
        self.assertEqual(self.nightly(), "1 reminder, 0 expired")
        self.assertEqual(self.open(code)[0], 200)
        self.assertEqual(self.nightly(), "0 reminders, 0 expired")
        self.assertEqual(self.one(1)["state"], "collected")

    def test_extend(self):
        self.start(parcel(1, "111222"), parcel(2, "333444"))
        self.assertEqual((self.one(1)["last_day"], self.one(1)["extended"]), ("2026-11-10", False))
        self.assertEqual(self.post("/parcels/1/extend", {"days": 3}), (200, {"id": 1, "last_day": "2026-11-13"}))
        self.assertEqual([(p["last_day"], p["extended"]) for p in self.get("/parcels")["parcels"]], [("2026-11-13", True), ("2026-11-10", False)])
        self.at("2026-11-14T03:00:00Z")
        self.assertEqual([p["state"] for p in self.get("/parcels")["parcels"]], ["waiting", "expired"])

    def test_extend_takes_one_to_seven_days(self):
        self.start(parcel(1, "111222"))
        for days in (0, 8, -1, "3", 2.5, None):
            self.assertEqual(self.error(self.post("/parcels/1/extend", {"days": days})), (400, "bad days"), days)
        self.assertEqual(self.post("/parcels/1/extend", {"days": 7})[1]["last_day"], "2026-11-17")

    def test_extend_works_once(self):
        self.start(parcel(1, "111222"))
        self.post("/parcels/1/extend", {"days": 1})
        self.assertEqual(self.error(self.post("/parcels/1/extend", {"days": 1})), (409, "already extended"))
        self.assertEqual(self.one(1)["last_day"], "2026-11-11")

    def test_final_reminder_for_the_new_last_day(self):
        self.start(parcel(1, "111222"))
        self.post("/parcels/1/extend", {"days": 3})
        moments = [f"2026-11-{day:02}T18:00:00Z" for day in range(6, 15)]
        self.assertEqual(self.days(*moments), [["first"], [], [], [], [], [], ["final"], [], []])

    def test_report_says_who_extended(self):
        self.start(parcel(1, "111222"), parcel(2, "333444"))
        self.post("/parcels/1/extend", {"days": 3})
        self.open("111222"), self.open("333444")
        self.assertEqual(sorted(line.split(",")[-1] for line in self.report("2026-11")), ["", "extended", "no", "yes"])

    def test_code_and_extend_refuse_other_parcels(self):
        self.start(parcel(1, "111222", state="collected", closed="2026-11-03T19:00:00Z", paid="0.00"))
        for path in ("code", "extend"):
            self.assertEqual(self.error(self.post(f"/parcels/1/{path}", {"days": 2})), (409, "not waiting"))
            self.assertEqual(self.error(self.post(f"/parcels/9/{path}", {"days": 2})), (404, "no such parcel"))


if __name__ == "__main__":
    unittest.main()
