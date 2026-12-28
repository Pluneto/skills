import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from timetable.cli import main


class Timetable(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "timetable.json"
        patch = mock.patch.dict(os.environ, {"TIMETABLE_FILE": str(self.file)})
        patch.start()
        self.addCleanup(patch.stop)

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(list(args)), 0)
        return out.getvalue().splitlines()

    def pottery(self):
        self.run_cli("add", "pottery", "Pottery", "Room 2", "2026-09-01", "18:00", "90", "--repeat", "weekly")

    def test_weekly_course(self):
        self.pottery()
        self.assertEqual(self.run_cli("agenda", "2026-09-08"), ["18:00-19:30  Pottery (Room 2)"])
        self.assertEqual(self.run_cli("agenda", "2026-09-09"), [])

    def test_cancel_and_restore(self):
        self.pottery()
        self.run_cli("cancel", "pottery", "2026-09-08")
        self.assertEqual(self.run_cli("agenda", "2026-09-08"), [])
        self.run_cli("restore", "pottery", "2026-09-08")
        self.assertEqual(len(self.run_cli("agenda", "2026-09-08")), 1)

    def test_move(self):
        self.pottery()
        self.run_cli("move", "pottery", "2026-09-08", "2026-09-10", "19:00")
        self.assertEqual(self.run_cli("agenda", "2026-09-08"), [])
        self.assertEqual(self.run_cli("agenda", "2026-09-10"), ["19:00-20:30  Pottery (Room 2)"])

    def test_move_to_an_earlier_day(self):
        self.pottery()
        self.run_cli("move", "pottery", "2026-09-22", "2026-09-03", "19:00")
        self.assertEqual(self.run_cli("agenda", "2026-09-03"), ["19:00-20:30  Pottery (Room 2)"])

    def test_monthly_skips_short_months(self):
        self.run_cli("add", "film", "Film", "Hall", "2026-05-31", "15:00", "60", "--repeat", "monthly", "--count", "3")
        self.assertEqual(self.run_cli("next", "film", "--after", "2026-06-01"), ["2026-07-31 15:00"])
        self.assertEqual(self.run_cli("next", "film", "--after", "2026-08-01"), ["2026-08-31 15:00"])
        self.assertEqual(self.run_cli("next", "film", "--after", "2026-09-01"), ["none"])

    def test_clashes(self):
        self.pottery()
        self.run_cli("add", "yoga", "Yoga", "Room 2", "2026-09-08", "19:00", "60")
        self.run_cli("add", "chess", "Chess", "Room 2", "2026-09-08", "20:00", "60")
        self.assertEqual(self.run_cli("clashes", "2026-09-01", "2026-09-30"),
                         ["2026-09-08 Room 2: Pottery 18:00 / Yoga 19:00"])

    def test_hours(self):
        self.pottery()
        self.assertEqual(self.run_cli("hours", "pottery", "2026-09-01", "2026-09-30"), ["7.5"])

    def test_export(self):
        self.pottery()
        out = "\n".join(self.run_cli("export", "2026-09-08", "2026-09-08"))
        self.assertIn("UID:pottery-2@timetable", out)
        self.assertIn("DTSTART:20260908T170000Z", out)

    def test_file_keys(self):
        self.pottery()
        course = json.loads(self.file.read_text())["courses"][0]
        self.assertEqual(course["start"], "2026-09-01T17:00:00Z")

    def new_york(self, *courses):
        self.file.write_text(json.dumps({"zone": "America/New_York", "courses": list(courses)}))

    def test_wall_clock_after_the_change(self):
        self.pottery()
        self.assertEqual(self.run_cli("agenda", "2026-11-03"), ["18:00-19:30  Pottery (Room 2)"])
        self.assertIn("DTSTART:20261103T180000Z", self.run_cli("export", "2026-11-03", "2026-11-03"))

    def test_late_course_is_cancelled_moved_and_ended_by_its_own_day(self):
        self.new_york({"id": "life", "title": "Life", "room": "A", "start": "2026-09-15T00:30:00Z", "minutes": 60,
                       "repeat": "weekly", "until": "2026-10-05"})
        self.run_cli("cancel", "life", "2026-09-21")
        self.run_cli("move", "life", "2026-09-28", "2026-09-30", "21:00")
        self.assertEqual(self.run_cli("agenda", "2026-09-21"), [])
        self.assertEqual(self.run_cli("agenda", "2026-09-28"), [])
        self.assertEqual(self.run_cli("agenda", "2026-09-30"), ["21:00-22:00  Life (A)"])
        self.assertEqual(self.run_cli("next", "life", "--after", "2026-10-01"), ["2026-10-05 20:30"])
        self.run_cli("cancel", "life", "2026-09-30")
        self.assertEqual(self.run_cli("agenda", "2026-09-30"), [])
        self.run_cli("restore", "life", "2026-09-30")
        self.assertEqual(len(self.run_cli("agenda", "2026-09-30")), 1)

    def test_clash_across_utc_midnight(self):
        self.new_york(*({"id": name, "title": name, "room": "A", "start": start, "minutes": 120}
                        for name, start in (("One", "2026-09-14T23:00:00Z"), ("Two", "2026-09-15T00:30:00Z"))))
        self.assertEqual(self.run_cli("clashes", "2026-09-14", "2026-09-14"), ["2026-09-14 A: One 19:00 / Two 20:30"])

    def test_night_of_the_change(self):
        self.new_york({"id": "dark", "title": "Dark", "room": "A", "start": "2026-03-07T07:30:00Z", "minutes": 60,
                       "repeat": "daily"})
        self.assertEqual(self.run_cli("agenda", "2026-03-08"), ["03:30-04:30  Dark (A)"])
        self.assertEqual(self.run_cli("agenda", "2026-03-09"), ["02:30-03:30  Dark (A)"])


if __name__ == "__main__":
    unittest.main()
