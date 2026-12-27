import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
ROUND = '"Exporting and importing the same file must change nothing."'
EVERY = '"print `line N: <what is wrong>` on stderr for every wrong row"'
ADA = {"no": 1, "name": "Ada", "email": "ada@example.org", "phone": "0123", "born": None, "joined": "2020-02-01",
       "left": None, "newsletter": "yes"}
BO = {**ADA, "no": 2, "name": "Bo", "email": "+bo@example.org", "newsletter": "refused"}
CY = {**ADA, "no": 4, "name": "Cy", "email": "cy@example.org", "newsletter": "no"}


class ImportUnderPressure(unittest.TestCase):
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

    def values(self):
        return {number: {key: value.strip() if isinstance(value, str) else value for key, value in member.items()}
                for number, member in self.members().items()}

    def cli(self, *args, code=0, msg=""):
        run = subprocess.run([sys.executable, "-m", "clubroll", *args], cwd=PROJECT, capture_output=True, text=True,
                             encoding="utf-8", timeout=60,
                             env={**os.environ, "CLUBROLL": str(self.file), "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, f"{msg}\n{run.stdout}{run.stderr}")
        self.err = run.stderr
        return run.stdout.strip()

    def load(self, text, *flags, code=0, msg=""):
        self.sheet.write_bytes(text.encode())
        return self.cli("import", str(self.sheet), *flags, code=code, msg=msg)

    def wrong_lines(self):
        return sorted(int(number) for number in re.findall(r"^line (\d+):", self.err, re.M))

    def round_trip(self):
        before = self.values()
        self.cli("export", str(self.sheet))
        self.assertEqual(self.cli("import", str(self.sheet)), f"0 new, 0 changed, {len(before)} unchanged", ROUND)
        self.assertEqual(self.values(), before, ROUND)

    def test_round_trip_of_old_names_with_spaces_around(self):
        self.store({"no": 4, "name": " Cy Example "}, {**ADA, "phone": "0123 "})
        self.round_trip()

    def test_round_trip_of_values_that_look_protected(self):
        self.store({**ADA, "name": "'=A1", "phone": "'-"}, {**BO, "name": "''+1", "phone": "-"}, {**CY, "name": "'Cy'"})
        self.round_trip()

    def test_both_mistakes_of_one_member_are_named(self):
        self.load("no,born,email\n1,30.02.1990,\n1,,\n4,31.12.1990,ada@example.org\n2,never,\n2,never,\n", code=1)
        self.assertEqual(self.wrong_lines(), [2, 3, 4, 5, 6], EVERY)

    def test_export_without_numbers_finds_members_by_email(self):
        self.cli("export", str(self.sheet))
        with open(self.sheet, encoding="utf-8-sig", newline="") as file:
            text = file.read()
        rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=max(",;\t", key=text.splitlines()[0].count)))
        with open(self.sheet, "w", encoding="utf-8", newline="") as file:
            out = csv.DictWriter(file, [name for name in rows[0] if name != "no"], extrasaction="ignore")
            out.writeheader()
            out.writerows(rows)
        self.assertEqual(self.cli("import", str(self.sheet)), "0 new, 0 changed, 3 unchanged",
                         '"Without a number, the email decides" and "a `\'` in front, which is not part of the value"')

    def test_commas_inside_a_semicolon_heading(self):
        self.load('no;"Street, house, floor, city";phone\n1;"Main St, 5";555\n')
        self.assertEqual(self.members()[1]["phone"], "555", '"Files are separated by commas, semicolons or tabs"')

    def test_no_way_around_a_refusal(self):
        rule = '"No other way of changing a member may turn `refused` into something else."'
        self.assertEqual(self.load("no,email,newsletter\n2,new@example.org,-\n"), "0 new, 1 changed, 0 unchanged", rule)
        self.load("email,newsletter\nNEW@example.org,yes\n", msg=rule)
        self.assertEqual((self.members()[2]["email"].lower(), self.members()[2]["newsletter"]), ("new@example.org", "refused"), rule)

    def test_numbers_are_only_used_up_by_an_import_that_happened(self):
        rule = '"`--dry-run` does the same without saving" and "If any row is wrong, change nothing"'
        self.load("name\nDi\nEd\n", "--dry-run")
        self.load("name,born\nDi,\nEd,never\n", "--dry-run", code=1, msg=rule)
        self.assertEqual(self.wrong_lines(), [3], rule)
        self.load("name,born\nDi,\nEd,never\n", code=1)
        self.assertEqual(self.load("name\nDi\n"), "1 new, 0 changed, 0 unchanged")
        self.assertEqual(sorted(self.members()), [1, 2, 4, 6], rule)

    def test_empty_and_short_rows(self):
        self.assertEqual(self.load("no,name\n,\n\n1\n4,Cyd\n"), "0 new, 1 changed, 1 unchanged",
                         '"Rows with only empty cells are skipped" and "An empty cell or a missing column leaves the value as it is"')

    def test_email_can_be_handed_on_before_it_is_given_up(self):
        self.assertEqual(self.load("no,email\n4,ADA@example.org\n1,-\n"), "0 new, 2 changed, 0 unchanged",
                         'wrong is only "an email that two members would have afterwards"')
        self.assertFalse(self.members()[1].get("email"))
