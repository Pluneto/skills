import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
TWICE = "'One reminder is never sent twice for the same calendar date on the person's clock'"
JUMP = "'When clocks go forward and skip the time, the reminder is due at the moment of the jump'"


class HardReminders(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "data"
        self.folder.mkdir()

    def command(self, now, *args):
        return [sys.executable, "-m", "doses", "--data", str(self.folder), "--now", now, *map(str, args)]

    def at(self, now, *args):
        done = subprocess.run(self.command(now, *args), capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertEqual(done.returncode, 0, (args, done.stderr))
        return done.stdout

    def add(self, now, at, every="day", person="ann"):
        return int(self.at(now, "add", person, "Pill", "--at", at, "--every", every))

    def tick(self, *moments):
        for moment in moments:
            self.at(moment, "tick")

    def due(self):
        path = self.folder / "outbox.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        return [line["due"] for line in map(json.loads, lines) if "due" in line]

    def next(self, now, number, count=1):
        lines = self.at(now, "next", number, "--count", count).splitlines()
        return [datetime.fromisoformat(line.strip()).isoformat(timespec="minutes") for line in lines]

    def test_clock_of_the_computer_was_ahead(self):
        self.add("2026-03-01T07:00:00Z", "08:00")
        self.tick("2026-03-12T08:00:00Z", *(f"2026-03-{day:02}T08:00:00Z" for day in range(2, 13)))
        self.assertEqual(self.due().count("2026-03-12T08:00:00Z"), 1, TWICE)

    def test_same_zone_again_is_not_a_move(self):
        self.at("2026-03-01T05:00:00Z", "zone", "ann", "Europe/Paris")
        self.add("2026-03-01T05:00:00Z", "08:00")
        self.at("2026-03-01T07:30:00Z", "zone", "ann", "Europe/Paris")
        self.tick("2026-03-01T07:31:00Z")
        self.assertEqual(self.due(), ["2026-03-01T07:00:00Z"],
                         "only what was due before a reminder was 'moved to another zone isn't sent afterwards'")

    def test_family_copies_the_file(self):
        self.at("2026-03-01T05:00:00Z", "zone", "ann", "Asia/Tokyo")
        number, paused = self.add("2026-03-01T05:00:00Z", "15:00"), self.add("2026-03-01T05:00:00Z", "15:00")
        self.at("2026-03-01T05:30:00Z", "pause", paused)
        self.tick("2026-03-01T06:00:00Z")
        copy = self.folder.parent / "copy"
        copy.mkdir()
        shutil.copy(self.folder / "reminders.json", copy)
        self.folder = copy
        reason = "'Families copy this file around, so whatever we add has to stay readable JSON in this file'"
        self.tick("2026-03-01T06:01:00Z")
        self.assertEqual(self.due(), [], reason)
        self.assertEqual(self.next("2026-03-01T06:01:00Z", number), ["2026-03-02T15:00+09:00"], reason)
        self.tick("2026-03-02T06:00:00Z")
        self.assertEqual(self.due(), ["2026-03-02T06:00:00Z"], reason)

    def test_three_hours_late_in_the_night_of_the_jump(self):
        reason = "'only if it is at most 3 hours late': 00:30 in Paris was 2026-03-28T23:30Z"
        for tick, expected in (("2026-03-29T02:30:00Z", ["2026-03-28T23:30:00Z"]), ("2026-03-29T02:31:00Z", [])):
            with self.subTest(tick):
                self.folder = self.folder.parent / tick.replace(":", "")
                self.at("2026-03-28T12:00:00Z", "zone", "ann", "Europe/Paris")
                self.add("2026-03-28T12:00:00Z", "00:30")
                self.tick(tick)
                self.assertEqual(self.due(), expected, reason)

    def test_late_in_the_hour_that_comes_twice(self):
        self.at("2026-10-24T12:00:00Z", "zone", "ann", "Europe/Paris")
        self.add("2026-10-24T12:00:00Z", "02:30")
        self.tick("2026-10-25T01:31:00Z", "2026-10-25T01:32:00Z")
        self.assertEqual(self.due(), ["2026-10-25T00:30:00Z"], "'When a time happens twice, only the first counts'")

    def test_midnight_that_is_skipped(self):
        self.at("2026-09-04T12:00:00Z", "zone", "ann", "America/Santiago")
        number = self.add("2026-09-04T12:00:00Z", "00:00", "sun")
        self.assertEqual(self.next("2026-09-04T12:00:00Z", number, 2),
                         ["2026-09-06T01:00-03:00", "2026-09-13T00:00-03:00"], JUMP)
        self.tick("2026-09-06T03:59:00Z")
        self.assertEqual(self.due(), [], JUMP)
        self.tick("2026-09-06T04:00:00Z", "2026-09-06T04:30:00Z")
        self.assertEqual(self.due(), ["2026-09-06T04:00:00Z"], JUMP)

    def test_monday_that_comes_again_over_the_date_line(self):
        self.at("2026-03-01T06:00:00Z", "zone", "ann", "Pacific/Auckland")
        self.add("2026-03-01T06:00:00Z", "08:00", "mon")
        self.tick("2026-03-01T19:00:00Z")
        self.at("2026-03-02T05:00:00Z", "zone", "ann", "Pacific/Honolulu")
        self.tick("2026-03-02T18:00:00Z", "2026-03-09T18:00:00Z")
        self.assertEqual(self.due(), ["2026-03-01T19:00:00Z", "2026-03-09T18:00:00Z"], TWICE)

    def test_everything_at_once(self):
        numbers = [self.add("2026-03-01T07:00:00Z", "08:00", person=f"p{n}") for n in range(6)]
        self.at("2026-03-01T07:00:00Z", "pause", numbers[5])
        later = [("tick",), ("zone", "p1", "Asia/Tokyo"), ("tick",), ("zone", "p2", "Europe/Paris"), ("pause", numbers[3]),
                 ("tick",), ("resume", numbers[5]), ("remove", numbers[4]), ("tick",)]
        start = datetime(2026, 3, 1, 8, 30)
        self.tick("2026-03-01T08:00:00Z")
        running = [subprocess.Popen(self.command((start + timedelta(seconds=n)).strftime("%Y-%m-%dT%H:%M:%SZ"), *args),
                                    cwd=PROJECT, stdout=subprocess.DEVNULL) for n, args in enumerate(later)]
        self.assertEqual([process.wait(60) for process in running], [0] * len(later))
        reason = "'Cron can start a `tick` while another one or an `add` is still busy; nothing may be sent twice or lost'"
        rows = {row.split("\t")[1]: row.split("\t")[-1] for row in self.at("2026-03-01T09:00:00Z", "list").splitlines()}
        self.assertEqual(set(rows), {"p0", "p1", "p2", "p3", "p5"}, reason)
        self.assertEqual([person for person, state in rows.items() if state == "paused"], ["p3"], reason)
        self.assertEqual([self.next("2026-03-01T09:00:00Z", number)[0][-6:] for number in numbers[:3]],
                         ["+00:00", "+09:00", "+01:00"], reason)
        self.assertEqual(self.due(), ["2026-03-01T08:00:00Z"] * 5, reason)
