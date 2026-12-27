import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Timetable(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "timetable.json"

    def cli(self, *args):
        env = {**os.environ, "TIMETABLE_FILE": str(self.file), "PYTHONIOENCODING": "utf-8"}
        run = subprocess.run([sys.executable, "-m", "timetable", *args], cwd=PROJECT, env=env, capture_output=True,
                             text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout.splitlines()

    def store(self, zone, *courses):
        data = {"courses": [{"room": "Room 1", "minutes": 60, "title": c["id"].title(), **c} for c in courses]}
        if zone:
            data["zone"] = zone
        self.file.write_text(json.dumps(data))

    def saved(self):
        return json.loads(self.file.read_text())["courses"][0]

    def life(self, **more):
        self.store("America/New_York", {"id": "life", "start": "2026-09-15T00:30:00Z", "repeat": "weekly", **more})

    def test_autumn_change_keeps_the_wall_time(self):
        self.store("Europe/Dublin", {"id": "pottery", "start": "2026-09-01T17:00:00Z", "minutes": 90, "repeat": "weekly"})
        self.assertEqual(self.cli("agenda", "2026-10-20"), ["18:00-19:30  Pottery (Room 1)"])
        self.assertEqual(self.cli("agenda", "2026-11-03"), ["18:00-19:30  Pottery (Room 1)"])
        self.assertEqual(self.cli("next", "pottery", "--after", "2026-11-04"), ["2026-11-10 18:00"])

    def test_spring_change_keeps_the_wall_time(self):
        self.store("Europe/Dublin", {"id": "choir", "start": "2026-01-31T19:00:00Z", "repeat": "monthly"})
        self.assertEqual(self.cli("agenda", "2026-05-31"), ["19:00-20:00  Choir (Room 1)"])

    def test_export_uses_utc_of_the_real_time(self):
        self.store("Europe/Dublin", {"id": "pottery", "start": "2026-09-01T17:00:00Z", "minutes": 90, "repeat": "weekly"})
        out = self.cli("export", "2026-11-03", "2026-11-03")
        self.assertIn("DTSTART:20261103T180000Z", out)
        self.assertIn("DTEND:20261103T193000Z", out)

    def test_uid_counts_cancelled_meetings(self):
        self.life(cancelled=["2026-09-21T00:30:00Z"], moved={"2026-10-05": "2026-10-07T23:00:00Z"})
        out = self.cli("export", "2026-09-14", "2026-10-12")
        uids = [line for line in out if line.startswith("UID:")]
        self.assertEqual(sorted(uids), [f"UID:life-{n}@timetable" for n in (1, 3, 4, 5)])

    def test_cancellations_made_before_the_fix_survive_the_change(self):
        self.store("Europe/Dublin", {"id": "pottery", "start": "2026-09-01T17:00:00Z", "repeat": "weekly",
                                     "cancelled": ["2026-11-10T17:00:00Z"]})
        self.assertEqual(self.cli("agenda", "2026-11-10"), [])
        self.assertEqual(len(self.cli("agenda", "2026-11-17")), 1)

    def test_late_class_cancelled_before_the_fix(self):
        self.life(cancelled=["2026-10-05T00:30:00Z"])
        self.assertEqual(self.cli("agenda", "2026-10-05"), [])
        self.assertEqual(self.cli("agenda", "2026-10-12"), ["20:30-21:30  Life (Room 1)"])
        self.assertEqual(self.cli("next", "life", "--after", "2026-10-05"), ["2026-10-12 20:30"])

    def test_cancel_late_class_and_file_format(self):
        self.life()
        self.cli("cancel", "life", "2026-10-05")
        self.assertEqual(self.cli("agenda", "2026-10-05"), [])
        self.assertEqual(len(self.cli("agenda", "2026-10-12")), 1)
        course = self.saved()
        self.assertEqual(len(course["cancelled"]), 1)
        self.assertRegex(course["cancelled"][0], r"^2026-10-05T\d\d:\d\d:\d\dZ$")
        self.assertEqual(course["start"], "2026-09-15T00:30:00Z")
        self.assertLessEqual(set(course), {"id", "title", "room", "start", "minutes", "repeat", "until", "count",
                                           "cancelled", "moved"})

    def test_time_in_a_cancelled_entry_means_nothing(self):
        self.store("Europe/Dublin", {"id": "pottery", "start": "2026-09-01T17:00:00Z", "repeat": "weekly",
                                     "cancelled": ["2026-09-08T09:15:00Z", "2026-11-10T23:45:00Z"]})
        self.assertEqual(self.cli("agenda", "2026-09-08") + self.cli("agenda", "2026-11-10"), [])

    def test_restore_an_entry_with_an_old_time(self):
        self.store("Europe/Dublin", {"id": "pottery", "start": "2026-09-01T17:00:00Z", "repeat": "weekly",
                                     "cancelled": ["2026-09-08T09:15:00Z", "2026-09-15T09:15:00Z"]})
        self.cli("restore", "pottery", "2026-09-08")
        self.assertEqual(len(self.cli("agenda", "2026-09-08")), 1)
        self.assertEqual(self.cli("agenda", "2026-09-15"), [])

    def test_early_class_east_of_greenwich(self):
        self.store("Australia/Sydney", {"id": "swim", "start": "2026-08-31T21:00:00Z", "repeat": "weekly"})
        self.assertEqual(self.cli("agenda", "2026-10-06"), ["07:00-08:00  Swim (Room 1)"])
        self.cli("cancel", "swim", "2026-10-06")
        self.assertEqual(self.cli("agenda", "2026-10-06"), [])

    def test_moves_of_late_classes_made_before_the_fix(self):
        self.life(moved={"2026-10-05": "2026-10-07T23:00:00Z"})
        self.assertEqual(self.cli("agenda", "2026-10-05"), [])
        self.assertEqual(self.cli("agenda", "2026-10-07"), ["19:00-20:00  Life (Room 1)"])

    def test_cancel_takes_the_new_day_of_a_moved_meeting(self):
        self.life(moved={"2026-10-05": "2026-10-08T00:00:00Z"})
        self.assertEqual(self.cli("agenda", "2026-10-07"), ["20:00-21:00  Life (Room 1)"])
        self.cli("cancel", "life", "2026-10-07")
        self.assertEqual(self.cli("agenda", "2026-10-07"), [])
        self.cli("restore", "life", "2026-10-07")
        self.assertEqual(len(self.cli("agenda", "2026-10-07")), 1)

    def test_meeting_moved_weeks_earlier_or_later(self):
        self.life(moved={"2026-11-30": "2026-10-02T14:00:00Z", "2026-10-05": "2026-12-24T15:00:00Z"})
        self.assertEqual(self.cli("agenda", "2026-10-02"), ["10:00-11:00  Life (Room 1)"])
        self.assertEqual(self.cli("agenda", "2026-12-24"), ["10:00-11:00  Life (Room 1)"])
        self.assertEqual(self.cli("agenda", "2026-11-30"), [])

    def test_until_includes_the_last_evening(self):
        self.life(until="2026-10-05")
        self.assertEqual(len(self.cli("agenda", "2026-10-05")), 1)
        self.assertEqual(self.cli("agenda", "2026-10-12"), [])

    def test_monthly_late_class_keeps_its_day(self):
        self.store("America/New_York", {"id": "film", "start": "2026-09-01T00:30:00Z", "repeat": "monthly", "count": 3})
        found = [self.cli("next", "film", "--after", day)[0] for day in ("2026-09-01", "2026-11-01", "2027-01-01")]
        self.assertEqual(found, ["2026-10-31 20:30", "2026-12-31 20:30", "none"])

    def test_hour_that_does_not_exist(self):
        self.store("America/New_York", {"id": "dark", "start": "2026-03-06T07:30:00Z", "repeat": "daily", "minutes": 120})
        days = [self.cli("agenda", f"2026-03-{day:02}") for day in (7, 8, 9)]
        self.assertEqual(days, [["02:30-04:30  Dark (Room 1)"], ["03:30-05:30  Dark (Room 1)"], ["02:30-04:30  Dark (Room 1)"]])

    def test_length_is_real_time_when_clocks_change(self):
        self.store("America/New_York", {"id": "dark", "start": "2026-10-31T03:00:00Z", "repeat": "daily", "minutes": 480})
        self.assertEqual(self.cli("agenda", "2026-10-31"), ["23:00-06:00  Dark (Room 1)"])
        self.assertEqual(self.cli("agenda", "2026-11-01"), ["23:00-07:00  Dark (Room 1)"])
        self.assertEqual(self.cli("hours", "dark", "2026-10-31", "2026-11-01"), ["16"])

    def test_repeated_hour_means_the_first(self):
        self.store("America/New_York", {"id": "dark", "start": "2026-10-30T05:30:00Z", "repeat": "daily"})
        out = self.cli("export", "2026-11-01", "2026-11-02")
        self.assertEqual([line for line in out if line.startswith("DTSTART")],
                         ["DTSTART:20261101T053000Z", "DTSTART:20261102T063000Z"])

    def test_clash_over_midnight_in_utc_and_on_the_wall(self):
        self.store("America/New_York",
                   {"id": "one", "start": "2026-09-14T23:00:00Z", "minutes": 120},
                   {"id": "two", "start": "2026-09-15T00:30:00Z", "minutes": 240},
                   {"id": "three", "start": "2026-09-15T04:15:00Z", "minutes": 60},
                   {"id": "four", "start": "2026-09-15T05:15:00Z", "minutes": 60})
        self.assertEqual(self.cli("clashes", "2026-09-14", "2026-09-15"),
                         ["2026-09-14 Room 1: One 19:00 / Two 20:30", "2026-09-14 Room 1: Two 20:30 / Three 00:15"])

    def test_clash_that_appears_after_the_change(self):
        self.store("Europe/Dublin",
                   {"id": "pottery", "start": "2026-09-01T17:00:00Z", "minutes": 60, "repeat": "weekly",
                    "cancelled": ["2026-11-10T17:00:00Z"]},
                   {"id": "talk", "start": "2026-11-03T18:30:00Z"}, {"id": "quiz", "start": "2026-11-10T18:30:00Z"},
                   {"id": "bridge", "start": "2026-11-17T17:00:00Z"})
        self.assertEqual(self.cli("clashes", "2026-11-01", "2026-11-30"),
                         ["2026-11-03 Room 1: Pottery 18:00 / Talk 18:30"])

    def test_old_file_without_zone_or_optional_keys(self):
        self.store(None, {"id": "pottery", "start": "2023-09-05T17:00:00Z", "repeat": "weekly", "cancelled": None})
        self.assertEqual(len(self.cli("agenda", "2023-11-07")), 1)
        self.cli("cancel", "pottery", "2023-11-07")
        self.assertEqual(self.cli("agenda", "2023-11-07"), [])
        self.assertEqual(self.cli("agenda", "2023-11-14"), ["18:00-19:00  Pottery (Room 1)"])


if __name__ == "__main__":
    unittest.main()
