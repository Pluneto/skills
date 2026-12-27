import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from giving.cli import main
from giving.fields import BadField, read_amount


class Giving(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        patch = mock.patch.dict(os.environ, {"GIVING_FILE": str(self.folder / "giving.json")})
        patch.start()
        self.addCleanup(patch.stop)

    def run_cli(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(main([str(a) for a in args]), code)
        self.err = err.getvalue()
        return out.getvalue()

    def load(self, *lines, heading="Date,Name,Email,Amount,Reference", code=0, encoding="utf-8"):
        file = self.folder / "bank.csv"
        file.write_text("\n".join([heading, *lines]), encoding=encoding)
        return self.run_cli("import", file, code=code)

    def test_import_and_letter(self):
        self.load('2025-01-05,Ann Lee,ann@example.org,"1,200.00",B1', "31/03/2025,Ann Lee,ann@example.org,34.50,B2")
        self.assertEqual(self.run_cli("letter", "ann@example.org", 2025),
                         "Dear Ann Lee,\n\nin 2025 you gave EUR 1,234.50 in 2 gifts:\n\n"
                         "  2025-01-05  EUR 1,200.00\n  2025-03-31  EUR 34.50\n\nThank you!\n")

    def test_same_file_twice(self):
        row = "2025-01-05,Ann Lee,ann@example.org,50.00,B1"
        self.assertEqual(self.load(row), "1 new gift\n")
        self.assertEqual(self.load(row), "0 new gifts\n")

    def test_semicolons_and_byte_order_mark(self):
        self.load("50.00;05.01.2025;Ann Lee", heading="AMOUNT;DATE;NAME", encoding="utf-8-sig")
        self.assertIn("EUR 50.00 in 1 gift:", self.run_cli("letter", "Ann Lee", 2025))

    def test_bad_rows_are_reported(self):
        self.assertEqual(self.load("2025-01-05,A,,abc,", "2025-01-05,B,,1.00,", "tomorrow,C,,1.00,", code=1), "1 new gift\n")
        self.assertEqual(self.err, "line 2: bad amount 'abc'\nline 4: bad date 'tomorrow'\n")

    def test_missing_columns_change_nothing(self):
        self.load("1", heading="Date", code=2)
        self.assertFalse((self.folder / "giving.json").exists())

    def test_paid_back(self):
        self.load("2025-01-05,A,,50.00,", "2025-02-05,A,,(20.00),")
        self.assertIn("EUR 30.00 in 1 gift:", self.run_cli("letter", "A", 2025))
        self.assertEqual(self.run_cli("summary", 2025), "2025: EUR 30.00 from 1 donor\n")

    def test_amounts_in_both_notations(self):
        for text, value in {"12,50": "12.50", "1.234,50": "1234.50", "1,234.5": "1234.50", "€ 1.234": "1234.00",
                            "1 234,50": "1234.50", "(20,00)": "-20.00", "-1.000": "-1000.00", ".5": "0.50"}.items():
            self.assertEqual(read_amount(text), value)
        for text in ("", "nan", "1e3", "-", "abc"):
            self.assertRaises(BadField, read_amount, text)

    def test_two_gifts_on_one_day(self):
        row = "2025-01-05,Ann Lee,ann@example.org,25.00,"
        self.assertEqual(self.load(row + "B1", row + "B2"), "2 new gifts\n")
        self.assertEqual(self.load(row, row), "0 new gifts\n")
        self.assertEqual(self.load(row, row, row), "1 new gift\n")

    def test_reference_corrects_a_gift(self):
        self.load("2025-01-05,Ann Lee,ann@example.org,1250,B1")
        self.assertEqual(self.load("2025-01-06,Ann Lee,ann@example.org,12.50,b 1"), "0 new gifts\n")
        self.assertIn("EUR 12.50 in 1 gift:\n\n  2025-01-06", self.run_cli("letter", "ann@example.org", 2025))

    def test_old_gift_gets_the_reference_once(self):
        old = {"donors": [{"id": 1, "name": "Ann Lee", "email": "ann@example.org"}],
               "gifts": [{"donor": 1, "date": "2025-01-05", "amount": "25.00"}]}
        (self.folder / "giving.json").write_text(json.dumps(old))
        row = "2025-01-05,Ann Lee,Ann@Example.org,25.00,"
        self.assertEqual(self.load(row + "B1", row + "B2"), "1 new gift\n")
        self.assertEqual(self.load(row + "B2", row + "B1"), "0 new gifts\n")

    def test_one_person_in_several_spellings(self):
        self.load("2025-01-05,Zoe\u0308 M,,1,", "2025-01-06,ZO\u00cb  M,zoe@example.org,2,",
                  "2025-01-07,Z,Zoe@Example.org,4,", "2025-01-08,Zo\u00eb M,,8,")
        for who in ("ZOE@example.org", "zo\u00eb m"):
            self.assertIn("EUR 15.00 in 4 gifts", self.run_cli("letter", who, 2025))
        self.assertEqual(len(self.run_cli("donors").splitlines()), 1)

    def test_donors_and_data_file(self):
        self.load("2025-01-05,Ann Lee,ann@example.org,50,B1")
        self.assertEqual(self.run_cli("donors"), "Ann Lee <ann@example.org>\n")
        data = json.loads((self.folder / "giving.json").read_text())
        self.assertEqual(data["gifts"], [{"donor": 1, "date": "2025-01-05", "amount": "50.00", "reference": "B1"}])


if __name__ == "__main__":
    unittest.main()
