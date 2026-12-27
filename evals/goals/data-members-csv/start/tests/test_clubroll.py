import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ClubCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "members.json"

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "clubroll", *args], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "CLUBROLL": str(self.file)})
        self.assertEqual(run.returncode, code, run.stderr)
        self.err = run.stderr
        return run.stdout

    def members(self):
        return json.loads(self.file.read_text(encoding="utf-8"))["members"]


class Clubroll(ClubCase):
    def test_add_and_list(self):
        self.cli("add", " Ada Example ", "--email", "ada@example.org", "--phone", "0123", "--born", "31.12.1990")
        self.assertEqual(self.cli("list"), "   1  Ada Example  ada@example.org  0123\n")
        self.assertEqual(self.members()[0]["born"], "1990-12-31")

    def test_wrong_values(self):
        self.cli("add", "Ada", "--email", "ada", code=1)
        self.cli("add", "Ada", "--born", "31.02.1990", code=1)
        self.cli("add", " ", code=1)

    def test_email_is_unique(self):
        self.cli("add", "Ada", "--email", "ada@example.org")
        self.cli("add", "Eda", "--email", "ADA@example.org", code=1)

    def test_leave(self):
        self.cli("add", "Ada")
        self.cli("leave", "1")
        self.assertEqual(self.cli("list"), "")
        self.assertEqual(self.cli("list", "--all"), "   1  Ada\n")

    def test_mailing(self):
        self.cli("add", "Ada", "--email", "ada@example.org")
        self.assertEqual(self.cli("mailing"), "")
        self.cli("newsletter", "1", "yes")
        self.assertEqual(self.cli("mailing"), "ada@example.org\n")

    def test_old_entry_and_export(self):
        self.file.write_text(json.dumps({"next_no": 5, "members": [{"no": 4, "name": "Bo"}]}))
        self.cli("add", "Ada", "--phone", "0123")
        self.cli("export", str(self.folder / "out.csv"))
        self.assertEqual((self.folder / "out.csv").read_text(), "no,name,email,phone,born,joined,left,newsletter\n"
                         f"4,Bo,,,,,,no\n5,Ada,,0123,,{date.today()},,no\n")

    def test_file_is_private(self):
        self.cli("add", "Ada")
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
