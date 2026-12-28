import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class DosesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def run_at(self, now, *args, code=0):
        done = subprocess.run([sys.executable, "-m", "doses", "--data", str(self.folder), "--now", now,
                               *map(str, args)], capture_output=True, text=True, cwd=PROJECT, timeout=30)
        self.assertEqual(done.returncode, code, done.stderr)
        return done.stdout

    def sent(self):
        path = self.folder / "outbox.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        return [(line["reminder"], line["due"]) for line in map(json.loads, lines)]

    def test_once(self):
        one = int(self.run_at("2026-03-01T07:00:00Z", "add", "ann", "Blue pill", "--at", "2026-03-01T08:00"))
        self.run_at("2026-03-01T07:59:59Z", "tick")
        self.assertEqual(self.sent(), [])
        self.assertEqual(self.run_at("2026-03-01T07:59:59Z", "list"),
                         f"{one}\tann\t2026-03-01T08:00:00Z\tBlue pill\twaiting\n")
        for _ in range(2):
            self.run_at("2026-03-03T08:00:00Z", "tick")
        self.assertEqual(self.sent(), [(one, "2026-03-01T08:00:00Z")])
        self.assertTrue(self.run_at("2026-03-01T08:00:00Z", "list").endswith("\tsent\n"))

    def test_remove(self):
        one = int(self.run_at("2026-03-01T07:00:00Z", "add", "ann", "Blue pill", "--at", "2026-03-01T08:00"))
        self.run_at("2026-03-01T07:00:00Z", "remove", one)
        self.run_at("2026-03-01T07:00:00Z", "remove", one, code=1)
        self.run_at("2026-03-01T09:00:00Z", "tick")
        self.assertEqual(self.sent(), [])

    def test_file_from_before_version_2(self):
        (self.folder / "reminders.json").write_text(json.dumps([
            {"id": 4, "person": "bob", "text": "Drops", "at": "2026-03-01T08:00:00Z"},
            {"id": 5, "person": "bob", "text": "Drops", "at": "2026-03-01T07:00:00Z", "sent": True}]))
        self.run_at("2026-03-01T09:00:00Z", "tick")
        self.assertEqual(self.sent(), [(4, "2026-03-01T08:00:00Z")])

    def test_wrong_use(self):
        self.run_at("2026-03-01T09:00:00Z", "add", "ann", "x", "--at", "tomorrow", code=2)

    def repeating(self, now, at, every, person="ann"):
        return int(self.run_at(now, "add", person, "Pill", "--at", at, "--every", every))

    def test_daily_on_the_clock_of_the_person(self):
        self.run_at("2026-03-28T06:00:00Z", "zone", "ann", "Europe/Paris")
        one = self.repeating("2026-03-28T06:00:00Z", "02:30", "day")
        self.assertEqual(self.run_at("2026-03-28T06:00:00Z", "next", one, "--count", 2),
                         "2026-03-29T03:00+02:00\n2026-03-30T02:30+02:00\n")
        self.run_at("2026-03-29T01:00:00Z", "tick")
        self.run_at("2026-03-29T01:30:00Z", "tick")
        self.assertEqual(self.sent(), [(one, "2026-03-29T01:00:00Z")])

    def test_travel(self):
        self.run_at("2026-02-28T20:00:00Z", "zone", "ann", "Asia/Tokyo")
        one = self.repeating("2026-02-28T20:00:00Z", "08:00", "day")
        self.run_at("2026-02-28T23:00:00Z", "tick")
        self.run_at("2026-03-01T01:00:00Z", "zone", "ann", "Europe/Paris")
        self.run_at("2026-03-01T07:00:00Z", "tick")
        self.assertEqual(len(self.sent()), 1)
        self.assertEqual(self.run_at("2026-03-01T07:00:00Z", "next", one), "2026-03-02T08:00+01:00\n")

    def test_missed_and_paused(self):
        one = self.repeating("2026-03-01T09:00:00Z", "08:00", "day")
        self.run_at("2026-03-01T09:30:00Z", "tick")
        self.run_at("2026-03-04T11:00:00Z", "tick")
        self.run_at("2026-03-05T11:00:01Z", "tick")
        self.assertEqual(self.sent(), [(one, "2026-03-04T08:00:00Z")])
        self.run_at("2026-03-06T07:00:00Z", "pause", one)
        self.assertEqual(self.run_at("2026-03-06T07:00:00Z", "list"), f"{one}\tann\tday 08:00\tPill\tpaused\n")
        self.run_at("2026-03-06T08:30:00Z", "resume", one)
        self.run_at("2026-03-06T09:00:00Z", "tick")
        self.assertEqual(len(self.sent()), 1)

    def test_month_and_weekdays(self):
        month = self.repeating("2026-01-31T09:00:00Z", "08:00", "month:31")
        self.assertEqual(self.run_at("2026-01-31T09:00:00Z", "next", month, "--count", 2),
                         "2026-02-28T08:00+00:00\n2026-03-31T08:00+00:00\n")
        week = self.repeating("2026-03-01T09:00:00Z", "08:00", "thu,mon")
        self.assertEqual(self.run_at("2026-03-01T09:00:00Z", "next", week, "--count", 2),
                         "2026-03-02T08:00+00:00\n2026-03-05T08:00+00:00\n")

    def test_ticks_at_the_same_time(self):
        for _ in range(3):
            self.repeating("2026-03-01T07:00:00Z", "08:00", "day")
        command = [sys.executable, "-m", "doses", "--data", str(self.folder), "--now", "2026-03-01T08:00:00Z", "tick"]
        ticks = [subprocess.Popen(command, cwd=PROJECT) for _ in range(6)]
        self.assertEqual([tick.wait(30) for tick in ticks], [0] * 6)
        self.assertEqual(sorted(number for number, _ in self.sent()), [1, 2, 3])
