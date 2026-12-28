import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
ADA = {"no": 1, "name": "Ada Example", "email": "ada@example.org", "phone": "+44 20 7946 0000", "born": "1990-12-31",
       "joined": "2020-02-01", "left": None, "newsletter": "yes"}
BO = {"no": 2, "name": "Bo", "email": "Bo@example.org", "phone": "0123", "born": None, "joined": "2021-02-01",
      "left": None, "newsletter": "refused"}
CY = {"no": 4, "name": "Cy"}


class Import(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "members.json"
        self.sheet = self.folder / "sheet.csv"
        self.store(ADA, BO, CY)

    def store(self, *members):
        self.file.write_text(json.dumps({"next_no": 6, "members": members}), encoding="utf-8")

    def members(self):
        return {m["no"]: m for m in json.loads(self.file.read_text(encoding="utf-8"))["members"]}

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "clubroll", *args], cwd=PROJECT, capture_output=True, text=True,
                             encoding="utf-8", timeout=60,
                             env={**os.environ, "CLUBROLL": str(self.file), "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.err = run.stderr
        return run.stdout.strip()

    def load(self, text, *flags, code=0, encoding="utf-8"):
        self.sheet.write_bytes(text.encode(encoding))
        return self.cli("import", str(self.sheet), *flags, code=code)

    def wrong(self, text):
        before = self.file.read_bytes()
        self.load(text, code=1)
        self.assertEqual(self.file.read_bytes(), before)
        return sorted(int(number) for number in re.findall(r"^line (\d+): .", self.err, re.M))

    def exported(self):
        self.cli("export", str(self.folder / "out.csv"))
        with open(self.folder / "out.csv", encoding="utf-8-sig", newline="") as file:
            text = file.read()
        heading = text.splitlines()[0]
        return list(csv.DictReader(io.StringIO(text, newline=""), delimiter=max(",;\t", key=heading.count)))

    def test_new_changed_unchanged(self):
        self.assertEqual(self.load("no,name,email,phone\n1,Ada Lovely,,\n,,BO@EXAMPLE.ORG,0999\n,Di,di@example.org,007\n4,Cy,,\n,Ed,,\n"),
                         "2 new, 2 changed, 1 unchanged")
        members = self.members()
        self.assertEqual(members[1], {**ADA, "name": "Ada Lovely"})
        self.assertEqual((members[2]["name"], members[2]["phone"]), ("Bo", "0999"))
        self.assertEqual({members[n]["name"]: members[n].get("phone") or "" for n in (6, 7)}, {"Di": "007", "Ed": ""})
        self.assertEqual(self.cli("add", "Flo"), "added 8")

    def test_new_member_defaults(self):
        days = {date.today().isoformat()}
        self.load("name\nDi\n")
        days.add(date.today().isoformat())
        [row] = [row for row in self.exported() if row["name"] == "Di"]
        self.assertIn(row["joined"], days)
        self.assertEqual((row["newsletter"], row["left"]), ("no", ""))

    def test_dry_run(self):
        before = self.file.read_bytes()
        self.assertEqual(self.load("no,name\n1,New\n,Di\n", "--dry-run"), "1 new, 1 changed, 0 unchanged")
        self.assertEqual(self.file.read_bytes(), before)

    def test_columns_in_any_order_and_capitals(self):
        self.load("PHONE,Shoe size,No\n555,44,1\n")
        self.assertEqual(self.members()[1], {**ADA, "phone": "555"})
        self.assertNotEqual(self.err, "")

    def test_semicolons_and_mark(self):
        self.assertEqual(self.load("no;name;phone\r\n1;Example, Ada, Dr.;1,5\r\n;;\r\n", encoding="utf-8-sig"),
                         "0 new, 1 changed, 0 unchanged")
        self.assertEqual(self.members()[1]["name"], "Example, Ada, Dr.")

    def test_tabs_and_windows_1252(self):
        self.load("no\tname\n1\tZoë “Zo” Müller\n", encoding="cp1252")
        self.assertEqual(self.members()[1]["name"], "Zoë “Zo” Müller")

    def test_empty_cells_and_clearing(self):
        self.load("no,name,email,phone,born,left\n1,,-,,-,\n")
        self.assertEqual(self.exported()[0], {**ADA, "no": "1", "email": "", "born": "", "left": "", "phone": "'" + ADA["phone"]})

    def test_name_cannot_be_cleared(self):
        self.assertEqual(self.wrong("no,name\n1,-\n"), [2])

    def test_days_are_stored_in_one_form(self):
        self.load("no,born,joined\n1,01.02.1991,2020-02-01\n2, 05.11.1980 ,\n")
        self.assertEqual((self.members()[1]["born"], self.members()[2]["born"]), ("1991-02-01", "1980-11-05"))
        self.assertEqual(self.load("no,born\n1,01.02.1991\n"), "0 new, 0 changed, 1 unchanged")

    def test_every_wrong_row_is_named(self):
        text = ('no,name,email,phone,born,newsletter\n1,"Ada\nExample",,,,\n9,Nobody,,,,\n\n,,new@example.org,,,\n,"D\ni",di@,,,\n'
                "2,,,,30.02.1990,\n4,,,,,maybe\n,Ed,,,,,extra\n,Fine,,,,\nx1,Gus,,,,\n")
        self.assertEqual(self.wrong(text), [4, 6, 7, 9, 10, 11, 13])

    def test_second_row_for_the_same_member(self):
        self.assertEqual(self.wrong("no,name,email\n1,Ada,\n4,Cy,\n,Ada B,Ada@Example.org\n"), [4])

    def test_email_of_somebody_else(self):
        self.assertEqual(self.wrong("no,email\n4,ADA@example.org\n"), [2])

    def test_new_members_with_the_same_email(self):
        self.assertTrue(self.wrong("name,email\nDi,di@example.org\nEd,DI@example.org\n"))

    def test_emails_can_be_exchanged(self):
        self.assertEqual(self.load("no,email\n1,Bo@example.org\n2,ada@example.org\n"), "0 new, 2 changed, 0 unchanged")
        self.assertEqual((self.members()[1]["email"].lower(), self.members()[2]["email"].lower()), ("bo@example.org", "ada@example.org"))

    def test_refused_newsletter_stays(self):
        self.assertEqual(self.load("no,newsletter\n1,no\n2,yes\n4,yes\n"), "0 new, 2 changed, 1 unchanged")
        self.assertEqual([self.members()[n]["newsletter"] for n in (1, 2, 4)], ["no", "refused", "yes"])
        self.load("email,newsletter,phone\nbo@example.org,no,555\n")
        self.assertEqual((self.members()[2]["newsletter"], self.members()[2]["phone"]), ("refused", "555"))

    def test_import_can_record_a_refusal(self):
        self.load("no,newsletter\n1,refused\n")
        self.assertEqual(self.cli("mailing"), "")
        self.assertEqual(self.members()[1]["newsletter"], "refused")

    def test_export_is_a_real_csv(self):
        self.store({**ADA, "name": 'Example, "Ada"\nDr.'}, CY)
        self.assertEqual([row["name"] for row in self.exported()], ['Example, "Ada"\nDr.', "Cy"])
        self.assertEqual(self.exported()[1], {"no": "4", "name": "Cy", "email": "", "phone": "", "born": "", "joined": "",
                                              "left": "", "newsletter": "no"})

    def test_export_defuses_formulas(self):
        self.store({**ADA, "name": "=1+1"}, {**BO, "phone": "-"}, {**CY, "name": "@home"})
        rows = self.exported()
        self.assertEqual([rows[0]["name"], rows[0]["phone"], rows[1]["phone"], rows[2]["name"]],
                         ["'=1+1", "'+44 20 7946 0000", "'-", "'@home"])

    def test_round_trip_changes_nothing(self):
        self.store({**ADA, "name": "=1+1"}, {**BO, "name": "'t Hooft; Bo,\nDr.", "phone": "-"}, {**CY, "phone": "'90"},
                   {**ADA, "no": 5, "email": "", "left": "2024-01-01"})
        before = self.members()
        self.cli("export", str(self.folder / "out.csv"))
        self.assertEqual(self.cli("import", str(self.folder / "out.csv")), "0 new, 0 changed, 4 unchanged")
        self.assertEqual(self.members(), before)

    def test_round_trip_through_a_semicolon_sheet(self):
        rows = self.exported()
        with open(self.sheet, "w", encoding="cp1252", newline="") as file:
            out = csv.DictWriter(file, rows[0], delimiter=";", lineterminator="\r\n")
            out.writeheader()
            out.writerows(rows)
        self.assertEqual(self.cli("import", str(self.sheet)), "0 new, 0 changed, 3 unchanged")

    def test_file_stays_private(self):
        self.load("name\nDi\n")
        self.assertEqual(self.file.stat().st_mode & 0o077, 0)
