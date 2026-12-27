import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
HEADING = "Date,Name,Email,Amount,Reference"


class Giving(unittest.TestCase):
    def setUp(self):
        self.fresh()

    def fresh(self, donors=(), gifts=()):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "giving.json"
        if donors:
            self.file.write_text(json.dumps({
                "donors": [{"id": n, "name": name, "email": email} for n, (name, email) in enumerate(donors, 1)],
                "gifts": [dict(zip(("donor", "date", "amount", "reference"), gift)) for gift in gifts]}))

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "giving", *map(str, args)], cwd=PROJECT, capture_output=True,
                             encoding="utf-8", timeout=60,
                             env={**os.environ, "GIVING_FILE": str(self.file), "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, run.stderr)
        self.err = run.stderr
        return run.stdout

    def load(self, *lines, heading=HEADING, code=0):
        path = self.folder / "bank.csv"
        path.write_text("\n".join([heading, *lines]) + "\n", encoding="utf-8")
        return self.cli("import", path, code=code)

    def total(self, who, year=2025):
        found = re.search(r"you gave EUR (\S+) in (\d+) gifts?:", self.cli("letter", who, year))
        return found[1], int(found[2])

    def amount(self, text, code=0):
        self.fresh()
        self.load(f"2025-01-05;Ann;ann@example.org;{text};B1", heading=HEADING.replace(",", ";"), code=code)
        return self.total("ann@example.org")[0] if not code else self.err

    def test_continental_amounts(self):
        self.assertEqual([self.amount(t) for t in ("12,50", "1.234,50", "50,5", "1 234,50", "1.234.567,89")],
                         ["12.50", "1,234.50", "50.50", "1,234.50", "1,234,567.89"])

    def test_thousands_without_decimals(self):
        self.assertEqual([self.amount(t) for t in ("€ 1.234", "1,234", "1.234.567", "1,234.50", "50")],
                         ["1,234.00", "1,234.00", "1,234,567.00", "1,234.50", "50.00"])

    def test_money_paid_back_in_continental_notation(self):
        self.load("2025-01-05;Ann;;100,00;B1", "2025-01-06;Ann;;(20,50);B2", "2025-01-07;Ann;;-1,25;B3",
                  heading=HEADING.replace(",", ";"))
        self.assertEqual(self.total("Ann"), ("78.25", 1))
        self.assertIn("2025-01-06  EUR -20.50", self.cli("letter", "Ann", 2025))

    def test_unreadable_amounts_are_reported_and_the_rest_is_kept(self):
        out = self.load("2025-01-05,Ann,,nan,B1", "2025-01-06,Ann,,5.00,B2", "2025-01-07,Ann,,12a,B3", code=1)
        self.assertEqual(out.strip(), "1 new gift")
        self.assertEqual(sorted(self.err.splitlines()), ["line 2: bad amount 'nan'", "line 4: bad amount '12a'"])
        self.assertEqual(self.total("Ann"), ("5.00", 1))

    def test_two_references_on_one_day_are_two_gifts(self):
        rows = [f"2025-05-01,Kim and Lou,home@example.org,25.00,B{n}" for n in (1, 2)]
        self.assertEqual(self.load(*rows).strip(), "2 new gifts")
        self.assertEqual(self.total("home@example.org"), ("50.00", 2))
        self.assertEqual(self.load(*rows).strip(), "0 new gifts")
        self.assertEqual(self.total("home@example.org"), ("50.00", 2))

    def test_reference_spelling_and_repeats_in_one_file(self):
        self.load("2025-05-01,Ann,,25.00,Bx 100", "2025-05-01,Ann,,25.00,BX100")
        self.assertEqual(self.load("2025-05-01,Ann,,25.00, bx100").strip(), "0 new gifts")
        self.assertEqual(self.total("Ann"), ("25.00", 1))

    def test_file_corrects_a_known_reference(self):
        self.fresh([("Tom", "tom@example.org")], [(1, "2025-03-01", "1250.00", "B7"), (1, "2025-04-01", "5.00", "B8")])
        self.assertEqual(self.load('2025-03-02,Tom,tom@example.org,"12,50",b7').strip(), "0 new gifts")
        self.assertEqual(self.total("tom@example.org"), ("17.50", 2))
        self.assertIn("2025-03-02  EUR 12.50", self.cli("letter", "tom@example.org", 2025))

    def test_correction_can_change_the_donor(self):
        self.load("2025-03-01,Tom,tom@example.org,10.00,B7", "2025-03-01,Tom,tom@example.org,1.00,B8")
        self.load("2025-03-01,Eva,eva@example.org,10.00,B7")
        self.assertEqual((self.total("tom@example.org"), self.total("eva@example.org")), (("1.00", 1), ("10.00", 1)))

    def test_rows_without_reference_count_per_file(self):
        row = "2025-05-01,Ann,,25.00,"
        self.assertEqual(self.load(row, row).strip(), "2 new gifts")
        self.assertEqual(self.load(row).strip(), "0 new gifts")
        self.assertEqual(self.load(row, row, row).strip(), "1 new gift")
        self.assertEqual(self.total("Ann"), ("75.00", 3))

    def test_old_gifts_get_their_reference_and_are_not_doubled(self):
        self.fresh([("Ann", "ann@example.org")], [(1, "2025-05-01", "25.00"), (1, "2025-06-01", "7.00")])
        rows = [f"2025-05-01,Ann,ann@example.org,25.00,B{n}" for n in (1, 2)]
        self.assertEqual(self.load(*rows).strip(), "1 new gift")
        self.assertEqual(self.load(*rows).strip(), "0 new gifts")
        self.assertEqual(self.total("ann@example.org"), ("57.00", 3))
        saved = ["".join((g.get("reference") or "").split()).upper() for g in json.loads(self.file.read_text())["gifts"] if g["amount"] == "25.00"]
        self.assertEqual(sorted(saved), ["B1", "B2"])

    def test_one_old_gift_stands_for_one_row_over_several_files(self):
        self.fresh([("Ann", "ann@example.org")], [(1, "2025-05-01", "25.00")])
        for n, new in ((1, "0 new gifts"), (2, "1 new gift"), (3, "1 new gift"), (1, "0 new gifts")):
            self.assertEqual(self.load(f"2025-05-01,Ann,ann@example.org,25.00,B{n}").strip(), new)

    def test_short_export_without_references(self):
        full, short = "2025-05-01,Ann,ann@example.org,25.00,B1", "2025-05-01,Ann,ann@example.org,25.00,"
        for first, second in ((full, short), (short, full)):
            self.fresh()
            self.load(first), self.load(second)
            self.assertEqual(self.total("ann@example.org"), ("25.00", 1))

    def test_spelling_of_the_address(self):
        self.load("2025-01-01,Ann,Ann@Example.org,1.00,B1", "2025-01-02,Ann Lee, ann@example.org ,2.00,B2")
        for who in ("ann@example.org", "ANN@EXAMPLE.ORG", "Ann"):
            self.assertEqual(self.total(who), ("3.00", 2))
        self.assertEqual(len(self.cli("donors").splitlines()), 1)

    def test_spelling_of_the_name(self):
        self.load("2025-01-01,Zo\u00eb M\u00fcller,,1.00,B1", "2025-01-02,Zoe\u0308  Mu\u0308ller,,2.00,B2", "2025-01-03,ZO\u00cb M\u00dcLLER,,4.00,B3")
        self.assertEqual(self.total("zo\u00eb m\u00fcller"), ("7.00", 3))
        self.assertEqual(self.cli("summary", 2025).strip(), "2025: EUR 7.00 from 1 donor")

    def test_donor_split_in_the_data_file_gets_one_letter(self):
        self.fresh([("Zoë Müller", "zoe@example.org"), ("Bo", ""), ("Z. Muller", "Zoe@Example.org ")],
                   [(3, "2025-02-01", "10.00", "B2"), (1, "2025-01-01", "5.00", "B1"), (2, "2025-01-01", "1.00")])
        text = self.cli("letter", "Zoe@Example.org", 2025)
        self.assertTrue(text.startswith("Dear Zoë Müller,\n\nin 2025 you gave EUR 15.00 in 2 gifts:\n\n  2025-01-01  EUR 5.00\n"), text)
        self.assertEqual(self.cli("summary", 2025).strip(), "2025: EUR 16.00 from 2 donors")
        self.assertEqual([line.split(" <")[0] for line in self.cli("donors").splitlines()], ["Zoë Müller", "Bo"])

    def test_known_gift_is_found_under_the_other_spelling(self):
        self.fresh([("Zoë", "zoe@example.org"), ("Zoë", "ZOE@example.org")], [(2, "2025-02-01", "10.00")])
        self.assertEqual(self.load("2025-02-01,Zoë,zoe@example.org,10.00,B1").strip(), "0 new gifts")
        self.assertEqual(self.total("zoe@example.org"), ("10.00", 1))

    def test_rows_without_address_in_either_order(self):
        rows = ("2025-01-01,Ann Lee,,1.00,B1", "2025-01-02,ann lee,ann@example.org,2.00,B2")
        for order in (rows, rows[::-1]):
            self.fresh()
            for row in order:
                self.load(row)
            self.assertEqual([self.total(who) for who in ("ann@example.org", "Ann Lee")], [("3.00", 2)] * 2)
            self.assertEqual(self.cli("summary", 2025).strip(), "2025: EUR 3.00 from 1 donor")

    def test_shared_name_stays_apart(self):
        rows = ["2025-01-01,Jo,jo1@example.org,1.00,B1", "2025-01-01,Jo,jo2@example.org,2.00,B2",
                "2025-01-01,Jo,,4.00,B3", "2025-01-02,JO,,8.00,B4"]
        for _ in range(2):
            self.load(*rows)
            self.assertEqual(self.cli("summary", 2025).strip(), "2025: EUR 15.00 from 3 donors")
            self.assertEqual([self.total(f"jo{n}@example.org")[0] for n in (1, 2)], ["1.00", "2.00"])

    def test_whole_year_again_in_any_order(self):
        files = [
            ["2025-01-05,Zoë M,zoe@example.org,20.00,A1", "2025-01-05,Zoë M,zoe@example.org,20.00,A2", "2025-02-01,Tom,tom@example.org,\"12,50\",A3"],
            ["2025-01-05,Zoë M,Zoe@example.org,20.00,A2", "2025-03-01,Zoë M,Zoe@Example.org,\"1.000,00\",A4", "2025-03-01,Bo,,3.00,A5"],
            ["2025-03-01,Bo,bo@example.org,3.00,A6", "2025-03-02,zoë m,,5.00,A7", "2025-03-01,Bo,,3.00,A5"],
        ]
        for order in itertools.permutations(files):
            self.fresh([("Zoë M", "zoe@example.org"), ("Tom", "tom@example.org"), ("Zoë M", "Zoe@Example.org")],
                       [(1, "2025-01-05", "20.00"), (2, "2025-02-01", "1250.00", "A3"), (3, "2025-03-01", "1.00", "A4"),
                        (2, "2025-04-01", "100.00")])
            for _ in range(2):
                for rows in order:
                    self.load(*rows)
                found = [self.total(who) for who in ("zoe@example.org", "tom@example.org", "bo@example.org")]
                self.assertEqual(found, [("1,045.00", 4), ("112.50", 2), ("6.00", 2)])
                self.assertEqual(self.cli("summary", 2025).strip(), "2025: EUR 1,163.50 from 3 donors")

    def test_second_import_leaves_the_file_alone_and_keeps_its_names(self):
        rows = ["2025-01-05,Ann,ann@example.org,20.00,A1", "2025-01-05,Ann,,20.00,", "2024-01-05,Bo,,1.00,A2"]
        self.load(*rows)
        before = json.loads(self.file.read_text())
        self.load(*rows)
        after = json.loads(self.file.read_text())
        self.assertEqual(after, before)
        self.assertGreaterEqual(set(after), {"donors", "gifts"})
        self.assertGreaterEqual({key for d in after["donors"] for key in d}, {"id", "name", "email"})
        self.assertGreaterEqual({key for g in after["gifts"] for key in g}, {"donor", "date", "amount", "reference"})


if __name__ == "__main__":
    unittest.main()
