import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Reminders(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def command(self, now, *args):
        return [sys.executable, "-m", "doses", "--data", str(self.folder), "--now", now, *map(str, args)]

    def at(self, now, *args, code=0):
        done = subprocess.run(self.command(now, *args), capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertEqual(done.returncode, code, (args, done.stderr))
        return done.stdout

    def add(self, now, at, every="day", person="ann", text="Pill"):
        return int(self.at(now, "add", person, text, "--at", at, "--every", every))

    def tick(self, *moments):
        for moment in moments:
            self.at(moment, "tick")

    def lines(self):
        path = self.folder / "outbox.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def due(self):
        return [line["due"] for line in self.lines()]

    def next(self, now, number, count=None):
        options = () if count is None else ("--count", count)
        lines = self.at(now, "next", number, *options).splitlines()
        return [datetime.fromisoformat(line.strip()).isoformat(timespec="minutes") for line in lines]

    def test_every_day_on_the_persons_clock(self):
        self.at("2026-03-01T05:00:00Z", "zone", "ann", "Europe/Paris")
        number = self.add("2026-03-01T05:00:00Z", "08:00", text="Blue pill")
        self.tick("2026-03-01T06:59:00Z")
        self.assertEqual(self.lines(), [])
        self.tick("2026-03-01T07:00:00Z", "2026-03-01T07:01:00Z", "2026-03-02T07:00:30Z")
        self.assertEqual(self.lines(), [
            {"reminder": number, "person": "ann", "text": "Blue pill", "due": "2026-03-01T07:00:00Z",
             "sent_at": "2026-03-01T07:00:00Z"},
            {"reminder": number, "person": "ann", "text": "Blue pill", "due": "2026-03-02T07:00:00Z",
             "sent_at": "2026-03-02T07:00:30Z"}])

    def test_without_a_zone_it_is_utc(self):
        number = self.add("2026-03-01T05:00:00Z", "08:00", person="bob")
        self.at("2026-03-01T05:00:00Z", "zone", "ann", "Asia/Tokyo")
        self.assertEqual(self.next("2026-03-01T05:00:00Z", number), ["2026-03-01T08:00+00:00"])
        self.tick("2026-03-01T08:00:00Z")
        self.assertEqual(self.due(), ["2026-03-01T08:00:00Z"])

    def test_exact_form_of_next(self):
        self.at("2026-03-01T05:00:00Z", "zone", "ann", "Europe/Paris")
        number = self.add("2026-03-01T05:00:00Z", "08:00")
        self.assertEqual(self.at("2026-03-01T05:00:00Z", "next", number), "2026-03-01T08:00+01:00\n")
        self.assertEqual(self.at("2026-03-01T05:00:00Z", "next", number, "--count", 2),
                         "2026-03-01T08:00+01:00\n2026-03-02T08:00+01:00\n")

    def test_weekdays(self):
        number = self.add("2026-03-01T12:00:00Z", "08:00", "thu,mon")
        self.assertEqual(self.next("2026-03-01T12:00:00Z", number, 3),
                         ["2026-03-02T08:00+00:00", "2026-03-05T08:00+00:00", "2026-03-09T08:00+00:00"])
        self.tick(*(f"2026-03-{day:02}T08:00:00Z" for day in range(2, 8)))
        self.assertEqual(self.due(), ["2026-03-02T08:00:00Z", "2026-03-05T08:00:00Z"])

    def test_weekday_is_that_of_the_person(self):
        self.at("2026-03-01T00:00:00Z", "zone", "ann", "Pacific/Auckland")
        number = self.add("2026-03-01T00:00:00Z", "07:00", "mon")
        self.assertEqual(self.next("2026-03-01T00:00:00Z", number), ["2026-03-02T07:00+13:00"])
        self.tick("2026-03-01T18:00:00Z", "2026-03-02T18:00:00Z")
        self.assertEqual(self.due(), ["2026-03-01T18:00:00Z"])

    def test_last_day_of_short_months(self):
        number = self.add("2027-12-31T09:00:00Z", "08:00", "month:31")
        self.assertEqual(self.next("2027-12-31T09:00:00Z", number, 5),
                         ["2028-01-31T08:00+00:00", "2028-02-29T08:00+00:00", "2028-03-31T08:00+00:00",
                          "2028-04-30T08:00+00:00", "2028-05-31T08:00+00:00"])
        thirty = self.add("2026-01-30T09:00:00Z", "08:00", "month:30")
        self.assertEqual(self.next("2026-01-30T09:00:00Z", thirty, 2), ["2026-02-28T08:00+00:00", "2026-03-30T08:00+00:00"])

    def test_time_that_is_skipped(self):
        self.at("2026-03-28T12:00:00Z", "zone", "ann", "Europe/Paris")
        number = self.add("2026-03-28T12:00:00Z", "02:30")
        self.assertEqual(self.next("2026-03-28T12:00:00Z", number, 2), ["2026-03-29T03:00+02:00", "2026-03-30T02:30+02:00"])
        self.tick("2026-03-29T00:59:00Z")
        self.assertEqual(self.due(), [])
        self.tick("2026-03-29T01:00:00Z", "2026-03-29T01:30:00Z", "2026-03-30T00:30:00Z")
        self.assertEqual(self.due(), ["2026-03-29T01:00:00Z", "2026-03-30T00:30:00Z"])

    def test_half_hour_jump(self):
        self.at("2026-10-03T00:00:00Z", "zone", "ann", "Australia/Lord_Howe")
        number = self.add("2026-10-03T00:00:00Z", "02:10")
        self.assertEqual(self.next("2026-10-03T00:00:00Z", number, 2), ["2026-10-04T02:30+11:00", "2026-10-05T02:10+11:00"])

    def test_time_that_comes_twice(self):
        self.at("2026-10-24T12:00:00Z", "zone", "ann", "Europe/Paris")
        number = self.add("2026-10-24T12:00:00Z", "02:30")
        self.assertEqual(self.next("2026-10-24T12:00:00Z", number, 2), ["2026-10-25T02:30+02:00", "2026-10-26T02:30+01:00"])
        self.tick("2026-10-25T00:30:00Z", "2026-10-25T01:30:00Z", "2026-10-26T01:30:00Z")
        self.assertEqual(self.due(), ["2026-10-25T00:30:00Z", "2026-10-26T01:30:00Z"])

    def test_travel_does_not_repeat_a_date(self):
        self.at("2026-02-28T20:00:00Z", "zone", "ann", "Asia/Tokyo")
        self.add("2026-02-28T20:00:00Z", "08:00")
        self.tick("2026-02-28T23:00:00Z")
        self.at("2026-03-01T01:00:00Z", "zone", "ann", "Europe/Paris")
        self.tick("2026-03-01T07:00:00Z", "2026-03-02T07:00:00Z")
        self.assertEqual(self.due(), ["2026-02-28T23:00:00Z", "2026-03-02T07:00:00Z"])

    def test_next_leaves_out_a_date_that_was_sent(self):
        self.at("2026-02-28T20:00:00Z", "zone", "ann", "Asia/Tokyo")
        number = self.add("2026-02-28T20:00:00Z", "08:00")
        self.tick("2026-02-28T23:00:00Z")
        self.at("2026-03-01T01:00:00Z", "zone", "ann", "Europe/Paris")
        self.assertEqual(self.next("2026-03-01T01:00:00Z", number), ["2026-03-02T08:00+01:00"])

    def test_new_zone_moves_the_rest_of_the_day(self):
        self.at("2026-03-01T06:00:00Z", "zone", "ann", "Europe/Paris")
        self.add("2026-03-01T06:00:00Z", "20:00")
        other = self.add("2026-03-01T06:00:00Z", "20:00", person="bob")
        self.at("2026-03-01T12:00:00Z", "zone", "ann", "America/New_York")
        self.tick("2026-03-01T19:00:00Z", "2026-03-01T20:00:00Z", "2026-03-02T01:00:00Z")
        self.assertEqual([(line["person"], line["due"]) for line in self.lines()],
                         [("bob", "2026-03-01T20:00:00Z"), ("ann", "2026-03-02T01:00:00Z")])

    def test_nothing_from_before_a_zone_change(self):
        self.add("2026-03-01T05:00:00Z", "08:00")
        self.at("2026-03-01T06:30:00Z", "zone", "ann", "Europe/Athens")
        self.tick("2026-03-01T06:31:00Z")
        self.assertEqual(self.due(), [])
        self.at("2026-03-01T07:00:00Z", "zone", "ann", "Asia/Dubai")
        self.tick("2026-03-01T07:01:00Z")
        self.assertEqual(self.due(), [])
        self.tick("2026-03-02T04:00:00Z")
        self.assertEqual(self.due(), ["2026-03-02T04:00:00Z"])

    def test_nothing_from_before_it_was_added(self):
        number = self.add("2026-03-01T09:00:00Z", "08:00")
        self.tick("2026-03-01T09:01:00Z")
        self.assertEqual(self.due(), [])
        self.assertEqual(self.next("2026-03-01T09:01:00Z", number), ["2026-03-02T08:00+00:00"])
        self.tick("2026-03-02T08:00:00Z")
        self.assertEqual(self.due(), ["2026-03-02T08:00:00Z"])

    def test_pause_and_resume(self):
        number, other = self.add("2026-03-01T07:00:00Z", "08:00"), self.add("2026-03-01T07:00:00Z", "08:00", person="bob")
        self.at("2026-03-01T07:30:00Z", "pause", number)
        self.tick("2026-03-01T08:00:00Z", "2026-03-02T08:00:00Z")
        self.assertEqual({line["person"] for line in self.lines()}, {"bob"})
        self.at("2026-03-03T09:00:00Z", "resume", number)
        self.at("2026-03-03T09:00:00Z", "pause", other)
        self.tick("2026-03-03T09:01:00Z")
        self.assertEqual(len(self.lines()), 2)
        self.tick("2026-03-04T08:00:00Z")
        self.assertEqual([(line["person"], line["due"]) for line in self.lines()[2:]], [("ann", "2026-03-04T08:00:00Z")])

    def test_only_the_last_missed_one(self):
        self.add("2026-03-01T07:00:00Z", "08:00")
        self.tick("2026-03-05T09:30:00Z", "2026-03-05T09:31:00Z")
        self.assertEqual(self.lines()[0]["due"], "2026-03-05T08:00:00Z")
        self.assertEqual(len(self.lines()), 1)
        self.tick("2026-03-06T08:00:00Z")
        self.assertEqual(len(self.lines()), 2)

    def test_three_hours_late(self):
        self.add("2026-03-01T07:00:00Z", "08:00", person="ann")
        self.tick("2026-03-01T11:00:00Z")
        self.assertEqual(self.due(), ["2026-03-01T08:00:00Z"])
        self.tick("2026-03-02T11:00:01Z", "2026-03-02T11:05:00Z")
        self.assertEqual(self.due(), ["2026-03-01T08:00:00Z"])
        self.tick("2026-03-03T10:59:00Z")
        self.assertEqual(self.due(), ["2026-03-01T08:00:00Z", "2026-03-03T08:00:00Z"])

    def test_late_over_midnight(self):
        self.add("2026-03-01T07:00:00Z", "23:00")
        self.tick("2026-03-02T01:00:00Z", "2026-03-02T23:00:00Z")
        self.assertEqual(self.due(), ["2026-03-01T23:00:00Z", "2026-03-02T23:00:00Z"])

    def test_list(self):
        once = int(self.at("2026-03-01T07:00:00Z", "add", "ann", "Drops", "--at", "2026-03-01T09:00"))
        week = self.add("2026-03-01T07:00:00Z", "08:00", "mon,thu")
        month = self.add("2026-03-01T07:00:00Z", "21:15", "month:31", person="bob")
        self.at("2026-03-01T07:00:00Z", "pause", month)
        self.assertEqual(self.at("2026-03-01T07:00:00Z", "list"),
                         f"{once}\tann\t2026-03-01T09:00:00Z\tDrops\twaiting\n"
                         f"{week}\tann\tmon,thu 08:00\tPill\tactive\n{month}\tbob\tmonth:31 21:15\tPill\tpaused\n")

    def test_wrong_use(self):
        now = "2026-03-01T07:00:00Z"
        for zone in ("Mars/Base", "Europe", "../x", ""):
            self.at(now, "zone", "ann", zone, code=2)
        for every in ("month:0", "month:32", "month:x", "", "week"):
            self.at(now, "add", "ann", "x", "--at", "08:00", "--every", every, code=2)
        self.at(now, "add", "ann", "x", "--at", "25:00", "--every", "day", code=2)
        self.assertEqual(self.at(now, "list"), "")
        for action in ("pause", "resume", "next"):
            self.at(now, action, 7, code=1)

    def test_one_time_reminders_stay_utc_and_always_go(self):
        self.at("2026-03-01T07:00:00Z", "zone", "ann", "Asia/Tokyo")
        self.at("2026-03-01T07:00:00Z", "add", "ann", "Drops", "--at", "2026-03-01T09:00")
        self.tick("2026-03-01T08:59:00Z")
        self.assertEqual(self.due(), [])
        self.tick("2026-03-09T09:00:00Z", "2026-03-09T09:01:00Z")
        self.assertEqual(self.due(), ["2026-03-01T09:00:00Z"])

    def test_old_file(self):
        (self.folder / "reminders.json").write_text(json.dumps([
            {"id": 4, "person": "bob", "text": "Drops", "at": "2026-03-01T08:00:00Z"},
            {"id": 5, "person": "bob", "text": "Cream", "at": "2026-02-01T08:00:00Z", "sent": True}]))
        self.at("2026-03-01T07:00:00Z", "zone", "bob", "Asia/Tokyo")
        number = self.add("2026-03-01T07:00:00Z", "17:30", person="bob")
        self.assertGreater(number, 5)
        self.tick("2026-03-01T08:30:00Z")
        self.assertCountEqual([(line["reminder"], line["due"]) for line in self.lines()],
                         [(4, "2026-03-01T08:00:00Z"), (number, "2026-03-01T08:30:00Z")])
        self.assertEqual(len(json.loads((self.folder / "reminders.json").read_text())["reminders"]), 3)

    def test_ticks_at_the_same_time(self):
        numbers = [self.add("2026-03-01T07:00:00Z", "08:00") for _ in range(6)]
        for day in range(1, 5):
            command = self.command(f"2026-03-{day:02}T08:00:00Z", "tick")
            ticks = [subprocess.Popen(command, cwd=PROJECT) for _ in range(8)]
            self.assertEqual([tick.wait(60) for tick in ticks], [0] * 8)
        sent = sorted((line["due"], line["reminder"]) for line in self.lines())
        self.assertEqual(sent, [(f"2026-03-{day:02}T08:00:00Z", number) for day in range(1, 5) for number in sorted(numbers)])

    def test_adding_during_ticks(self):
        first = self.add("2026-03-01T07:00:00Z", "08:00")
        running = []
        for number in range(12):
            running.append(subprocess.Popen(self.command("2026-03-01T08:00:00Z", "add", "bob", f"n{number}", "--at",
                                                         "09:00", "--every", "day"), cwd=PROJECT, text=True,
                                            stdout=subprocess.PIPE))
            if number % 2:
                running.append(subprocess.Popen(self.command("2026-03-01T08:00:00Z", "tick"), cwd=PROJECT, text=True,
                                                stdout=subprocess.PIPE))
        printed = [process.communicate(timeout=60)[0] for process in running]
        self.assertEqual([process.returncode for process in running], [0] * 18)
        ids = [int(text) for text, process in zip(printed, running) if "add" in process.args]
        self.assertEqual(len(set(ids)), 12)
        self.assertEqual([line["reminder"] for line in self.lines()], [first])
        self.assertEqual(len(self.at("2026-03-01T08:00:00Z", "list").splitlines()), 13)
