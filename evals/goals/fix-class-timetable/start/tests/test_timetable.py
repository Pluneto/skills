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


if __name__ == "__main__":
    unittest.main()
