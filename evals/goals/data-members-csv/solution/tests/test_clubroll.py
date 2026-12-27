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


class Import(ClubCase):
    def setUp(self):
        super().setUp()
        self.cli("add", "Example, Ada", "--email", "ada@example.org", "--phone", "+44 20")
        self.cli("add", "'t Hooft\nBo", "--email", "bo@example.org", "--phone", "-")
        self.cli("newsletter", "2", "refused")

    def load(self, text, *flags, code=0, encoding="utf-8"):
        (self.folder / "in.csv").write_bytes(text.encode(encoding))
        return self.cli("import", str(self.folder / "in.csv"), *flags, code=code)

    def test_round_trip(self):
        before = self.members()
        self.cli("export", str(self.folder / "out.csv"))
        self.assertIn("'+44 20", (self.folder / "out.csv").read_text())
        self.assertEqual(self.cli("import", str(self.folder / "out.csv")), "0 new, 0 changed, 2 unchanged\n")
        self.assertEqual(self.members(), before)

    def test_new_and_changed(self):
        text = "Name;EMAIL;born;phone;newsletter;shoe\nAda;ADA@example.org;1.2.1990;-;yes;4\n;;;;;\nZoë;;;;yes;\n;bo@example.org;;;yes;\n"
        self.assertEqual(self.load(text, "--dry-run", encoding="cp1252"), "1 new, 1 changed, 1 unchanged\n")
        self.assertEqual(len(self.members()), 2)
        self.load(text, encoding="cp1252")
        self.assertIn("shoe", self.err)
        ada, bo, zoe = self.members()
        self.assertEqual((ada["born"], ada["phone"], ada["newsletter"]), ("1990-02-01", "", "yes"))
        self.assertEqual((bo["newsletter"], zoe["no"], zoe["name"]), ("refused", 3, "Zoë"))

    def test_wrong_rows(self):
        before = self.members()
        self.load('no,name,email\n1,"A\nB",\n9,X,\n,,new@example.org\n1,,\n,Y,bo\n,Z,a@example.org,\n', code=1)
        self.assertEqual([line.split(":")[0] for line in self.err.splitlines()],
                         ["line 4", "line 5", "line 6", "line 7", "line 8", "clubroll"])
        self.assertEqual(self.members(), before)

    def test_emails_can_be_swapped_but_not_shared(self):
        self.load("no,email\n1,bo@example.org\n", code=1)
        self.load("no,email\n1,bo@example.org\n2,ada@example.org\n")
        self.assertEqual([m["email"] for m in self.members()], ["bo@example.org", "ada@example.org"])


if __name__ == "__main__":
    unittest.main()
