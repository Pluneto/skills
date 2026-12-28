import json
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
HEADING = "Date,Name,Email,Amount,Reference"


class HardGiving(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "giving.json"

    def seed(self, donors, gifts):
        names = ("donor", "date", "amount", "reference")
        self.file.write_text(json.dumps({
            "donors": [{"id": n, "name": name, "email": email} for n, (name, email) in enumerate(donors, 1)],
            "gifts": [dict(zip(names, gift)) for gift in gifts]}), encoding="utf-8")

    def cli(self, *args):
        run = subprocess.run([sys.executable, "-m", "giving", *map(str, args)], cwd=PROJECT, capture_output=True,
                             encoding="utf-8", timeout=60,
                             env={**os.environ, "GIVING_FILE": str(self.file), "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout

    def load(self, *lines):
        path = self.folder / "bank.csv"
        path.write_text("\n".join([HEADING, *lines]) + "\n", encoding="utf-8")
        return self.cli("import", path)

    def total(self, who):
        found = re.search(r"you gave EUR (\S+) in (\d+) gifts?:", self.cli("letter", who, 2025))
        return found[1], int(found[2])

    def test_correction_leaves_a_separate_gift_of_the_new_amount_alone(self):
        self.seed([("Sam Lee", "sam@example.org")], [(1, "2025-03-01", "50.00", "B1"), (1, "2025-03-01", "55.00")])
        for _ in range(2):
            self.load("2025-03-01,Sam Lee,sam@example.org,55.00,B1")
            self.assertEqual(self.total("sam@example.org"), ("110.00", 2),
                             "'If a known reference comes with another date, amount or donor, the bank has corrected it and the file "
                             "wins.' Only that gift changes, 'gifts paid in cash were entered from lists I no longer have'")

    def test_cash_gift_of_another_amount_is_never_the_bank_gift(self):
        self.seed([("Sam Lee", "sam@example.org")], [(1, "2025-03-01", "1250.00")])
        for _ in range(2):
            self.load('2025-03-01,Sam Lee,sam@example.org,"12,50",B1')
            self.assertEqual(self.total("sam@example.org"), ("1,262.50", 2),
                             "'there is a gift without one by the same donor, on the same date and with the same amount, then it is "
                             "that gift': 1250.00 is not the same amount as 12,50")

    def test_reference_stored_twice_by_the_old_version_is_one_gift(self):
        self.seed([("Tom", "tom@example.org"), ("Tom", "Tom@Example.org")],
                  [(1, "2025-03-01", "10.00", "B7"), (1, "2025-03-01", "12.00", "b 7"), (2, "2025-03-01", "12.00", "B7"),
                   (1, "2025-04-01", "5.00", "B8")])
        for _ in range(2):
            self.load("2025-03-01,Tom,tom@example.org,12.00,B7", "2025-04-01,Tom,tom@example.org,5.00,B8")
            self.assertEqual(self.total("tom@example.org"), ("17.00", 2),
                             "'The reference identifies a gift. Capitals and spaces in it make no difference.' and 'After that every "
                             "letter and the yearly summary must be correct'")

    def test_donor_stored_twice_is_one_person_with_that_name(self):
        self.seed([("Zoë Müller", "zoe@example.org"), ("Zoe\u0308 M\u00dcLLER", "Zoe@Example.org ")],
                  [(1, "2025-01-01", "5.00", "B1"), (2, "2025-02-01", "10.00", "B2")])
        self.load("2025-03-01,Zoë Müller,,20.00,B3")
        promise = ("'If exactly one person with an address has that name, it is that person' and 'Such entries count as one donor "
                   "everywhere: the first one gives the name'")
        for who in ("zoe@example.org", "Zoë Müller"):
            self.assertEqual(self.total(who), ("35.00", 3), promise)
        self.assertEqual(self.cli("summary", 2025).strip(), "2025: EUR 35.00 from 1 donor", promise)

    def test_gift_from_a_cash_list_belongs_to_the_donor_whose_address_comes_later(self):
        self.seed([("Ann Lee", ""), ("Bo", "bo@example.org")], [(1, "2024-12-31", "9.00"), (1, "2025-03-01", "25.00"), (1, "2025-03-02", "4.00")])
        self.load("2025-03-01,ann  lee,ann@example.org,25.00,B1", "2025-03-01,Ann Lee,ann@example.org,25.00,B2")
        promise = ("'it is that person, no matter which of the two was added first' and 'One old gift can only stand for one row.'")
        for who in ("ann@example.org", "Ann Lee"):
            self.assertEqual(self.total(who), ("54.00", 3), promise)

    def test_overlapping_exports_of_both_kinds_in_any_order(self):
        rng = random.Random(8)
        spellings = {"ann": ("Ann Lee,ann@example.org", "ANN LEE,Ann@Example.org", "Ann Lee,"),
                     "zoe": ("Zoë M,zoe@example.org", "Zoe\u0308 M,", "zoë m, zoe@example.org "), "tom": ("Tom,", "TOM,")}
        for turn in range(4):
            truth = [(rng.choice(sorted(spellings)), rng.randint(1, 6), rng.choice(("5.00", "-5.00", "1,000.00")), f"R{n}") for n in range(30)]

            def row(gift, full):
                who, day, amount, reference = gift
                return f'2025-05-0{day},{rng.choice(spellings[who])},"{amount}",{reference if full else ""}'

            files = [[row(g, True) for g in truth if g[1] in days] for days in ((1, 2, 3), (3, 4), (4, 5, 6), (2, 5))]
            files += [[row(g, False) for g in truth if g[1] in days] for days in ((1, 2), (2, 3, 4, 5), (6,))]
            self.seed([("Ann Lee", "ann@example.org"), ("Zoë M", ""), ("Zoë M", "ZOE@example.org"), ("Tom", "")],
                      [({"ann": 1, "zoe": rng.choice((2, 3)), "tom": 4}[who], f"2025-05-0{day}", amount.replace(",", ""))
                       for who, day, amount, _ in truth[:8]])
            for _ in range(2):
                for rows in rng.sample(files, len(files)):
                    self.load(*rng.sample(rows, len(rows)))
                for who, name in (("ann", "Ann Lee"), ("zoe", "zoë m"), ("tom", "Tom")):
                    amounts = [float(g[2].replace(",", "")) for g in truth if g[0] == who]
                    self.assertEqual(self.total(name), (f"{sum(amounts):,.2f}", sum(a > 0 for a in amounts)),
                                     "'import all bank files of 2025 once more over our existing data file, in whatever order they come "
                                     "out of the folder' and 'importing everything a second time must change nothing'")


if __name__ == "__main__":
    unittest.main()
