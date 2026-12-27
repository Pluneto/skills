import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

import warm

BERG, LUND, HOLM = ("Berg", "2019-01-01", None), ("Lund", "2019-01-01", None), ("Holm", "2019-01-01", None)
YEAR = ("2025", "2025-01-01", "2025-12-31", "1000.00")


def flat(name, area, meters, *people):
    return {"id": name, "area": area, "meters": [{"id": meter.removesuffix("!"), **({"unit": "MWh"} if meter.endswith("!") else {})} for meter in meters.split()],
            "tenancies": [{"name": who, "from": first, **({"to": last} if last else {})} for who, first, last in people]}


class House(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.house = Path(temp.name) / "house"

    def build(self, flats, readings, *years):
        self.house.mkdir(exist_ok=True)
        (self.house / "house.json").write_text(json.dumps({"flats": flats, "years": [
            {"name": name, "from": first, "to": last, "costs": {"gas": costs}} for name, first, last, costs in years or [YEAR]]}), encoding="utf-8")
        (self.house / "readings.csv").write_text("date;meter;value\n" + "\n".join(readings) + "\n", encoding="utf-8")

    def two_flats(self, *people, unit=""):
        ends = ("10,000", "13,650") if unit else ("1000", "4650")
        self.build([flat("A", 50, "m1" + unit, *people), flat("B", 50, "m2", HOLM)],
                   [f"2024-12-31;m1;{ends[0]}", f"2025-12-31;m1;{ends[1]}", "2024-12-31;m2;0", "2025-12-31;m2;3650"])

    def as_it_is(self):
        shutil.copytree(PROJECT / "house", self.house)

    def warm(self, *args):
        run = subprocess.run([sys.executable, "-m", "warm", args[0], str(self.house), *args[1:]], capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertNotIn("Traceback", run.stderr)
        return run.returncode, run.stdout, run.stderr

    def lines(self, *args, code=0):
        got, out, err = self.warm(*args)
        self.assertEqual(got, code, out + err)
        return out.splitlines()

    def bills(self, year="2025"):
        return warm.bills(warm.load(self.house), year)

    def totals(self, year="2025"):
        return {(bill.flat, bill.name): Decimal(str(bill.total)) for bill in self.bills(year)}

    def heat(self, year="2025"):
        return {(bill.flat, bill.name): (bill.days, bill.kwh) for bill in self.bills(year)}

    def near(self, wanted, found=None):
        found = found or self.heat()
        self.assertEqual({who: days for who, (days, _) in found.items()}, {who: days for who, (days, _) in wanted.items()})
        for who, (_, kwh) in wanted.items():
            self.assertAlmostEqual(found[who][1], kwh, delta=15, msg=str(who))

    def two_right_bills(self, data):
        self.assertEqual((data["year"], [sorted(bill) for bill in data["bills"]]), ("2025", [["days", "flat", "kwh", "name", "total"]] * 2))
        self.assertEqual([(bill["flat"], bill["name"], bill["days"], bill["total"]) for bill in data["bills"]], [("A", "Berg", 365, "500.00"), ("B", "Holm", 365, "500.00")])
        self.near({"A": (365, 3650), "B": (365, 3650)}, {bill["flat"]: (bill["days"], bill["kwh"]) for bill in data["bills"]})

    def issued(self, name):
        return json.loads((self.house / "issued" / f"{name}.json").read_text(encoding="utf-8"))

    def send(self, name, *bills):
        (self.house / "issued").mkdir(exist_ok=True)
        path = self.house / "issued" / f"{name}.json"
        path.write_text(json.dumps({"year": name[:4], "bills": [{"flat": where, "name": who, "days": 365, "kwh": 1, "total": total} for where, who, total in bills]}))
        return path

    def corrections(self, year="2025"):
        found = {}
        for line in self.lines("correct", "--year", year):
            if line.count("  ") == 3:
                where, who, amounts, difference = line.split("  ")
                found[where, who] = (*map(Decimal, amounts.split(" -> ")), Decimal(difference))
        return found


class Bills(House):
    def test_days_of_a_whole_year(self):
        self.build([flat("A", 50, "m1", BERG)], ["2023-12-31;m1;0", "2024-12-31;m1;3660", "2025-12-31;m1;7310"], ("2024", "2024-01-01", "2024-12-31", "10.00"), YEAR)
        self.assertEqual((self.heat("2024"), self.heat()), ({("A", "Berg"): (366, 3660)}, {("A", "Berg"): (365, 3650)}))

    def test_no_gap_between_two_tenants(self):
        self.two_flats(("Berg", "2019-01-01", "2025-05-31"), ("Lund", "2025-06-01", None))
        self.near({("A", "Berg"): (151, 1510), ("A", "Lund"): (214, 2140), ("B", "Holm"): (365, 3650)})

    def test_owner_pays_for_empty_days(self):
        self.two_flats(("Berg", "2019-01-01", "2025-03-31"), ("Lund", "2025-05-01", None))
        self.near({("A", "Berg"): (90, 900), ("A", "Lund"): (245, 2450), ("A", "(owner)"): (30, 300), ("B", "Holm"): (365, 3650)})

    def test_new_meter_that_nobody_read_when_the_tenant_moved(self):
        self.two_flats(("Berg", "2019-01-01", "2025-03-31"), ("Lund", "2025-04-01", None), unit="!")
        self.near({("A", "Berg"): (90, 900), ("A", "Lund"): (275, 2750), ("B", "Holm"): (365, 3650)})

    def test_reading_on_the_last_day_belongs_to_the_old_tenant(self):
        self.build([flat("A", 50, "m1!", ("Berg", "2019-01-01", "2025-03-31"), ("Lund", "2025-04-01", None))],
                   ["2024-12-31;m1;1.000", "2025-03-31;m1;3.500", "2025-12-31;m1;4.250"])
        self.assertEqual(self.heat(), {("A", "Berg"): (90, 2500), ("A", "Lund"): (275, 750)})

    def test_replaced_meter(self):
        self.build([flat("A", 50, "m1 m3!", BERG)], ["2024-12-31;m1;1000", "2025-08-20;m1;3000", "2025-08-20;m3;0,250", "2025-12-31;m3;1,750"])
        self.near({("A", "Berg"): (365, 3500)})

    def test_thirty_and_seventy_percent(self):
        self.build([flat("A", 75, "m1", BERG), flat("B", 25, "m2", LUND)], ["2024-12-31;m1;0", "2025-12-31;m1;1000", "2024-12-31;m2;0", "2025-12-31;m2;3000"])
        self.assertEqual(self.totals(), {("A", "Berg"): Decimal("400.00"), ("B", "Lund"): Decimal("600.00")})

    def test_bills_add_up_to_the_costs(self):
        self.as_it_is()
        for year, costs in (("2023", "4412.60"), ("2024", "4608.20"), ("2025", "5000.75")):
            self.assertEqual(sum(self.totals(year).values()), Decimal(costs), year)

    def test_cent_that_is_missing(self):
        self.build([flat(name, 50, f"m{name}", BERG) for name in "ABC"], [line for name in "ABC" for line in (f"2024-12-31;m{name};0", f"2025-12-31;m{name};1000")],
                   ("2025", "2025-01-01", "2025-12-31", "100.00"))
        self.assertEqual(self.totals(), {("A", "Berg"): Decimal("33.34"), ("B", "Berg"): Decimal("33.33"), ("C", "Berg"): Decimal("33.33")})

    def test_all_years_are_the_same_as_one_by_one(self):
        self.as_it_is()
        lines = []
        for year in ("2023", "2024", "2025"):
            lines += [f"== {year} ==", *self.lines("bills", "--year", year)]
        self.assertEqual(self.lines("bills"), lines)
        self.assertEqual([line.split("  ")[1] for line in lines if line.startswith("1L")], ["Berg"] * 3)


class Around(House):
    def test_issue_keeps_the_right_bills(self):
        self.two_flats(BERG, unit="!")
        self.lines("issue", "--year", "2025")
        self.two_right_bills(self.issued("2025"))
        self.lines("issue", "--year", "2025", code=1)


class Correct(House):
    def setUp(self):
        super().setUp()
        self.two_flats(BERG)

    def corrected(self, berg, holm, *more):
        path = self.send("2025", ("A", "Berg", berg), ("B", "Holm", holm), *more)
        return path, self.lines("correct", "--year", "2025")

    def bank(self):
        return (self.house / "issued" / "2025-2.csv").read_text(encoding="utf-8").splitlines()

    def test_second_time_there_is_nothing_to_do(self):
        path, _ = self.corrected("499.00", "500.00")
        self.two_right_bills({**self.issued("2025-2"), "bills": [{key: bill[key] for key in ("flat", "name", "days", "kwh", "total")} for bill in self.issued("2025-2")["bills"]]})
        before = {path.name: path.read_bytes() for path in (self.house / "issued").iterdir()}
        self.assertEqual(self.corrections(), {})
        self.assertEqual({path.name: path.read_bytes() for path in (self.house / "issued").iterdir()}, before)

    def test_form_line_of_a_correction(self):
        _, lines = self.corrected("510.29", "489.21")
        self.assertCountEqual(lines[:2], ["A  Berg  510.29 -> 500.00  -10.29", "B  Holm  489.21 -> 500.00  +10.79"])

    def test_form_side_without_a_bill(self):
        _, lines = self.corrected("499.00", "500.00", ("A", "(owner)", "2.35"))
        self.assertIn("A  (owner)  2.35 -> 0.00  -2.35", lines)

    def test_form_last_line(self):
        _, lines = self.corrected("510.29", "489.21")
        self.assertEqual(lines[-1], "sum  999.50 -> 1000.00  +0.50")

    def test_form_nothing_to_correct(self):
        _, lines = self.corrected("500.00", "500.00")
        self.assertEqual(lines, ["nothing to correct"])

    def test_form_names_of_the_files(self):
        self.send("2025-2", ("A", "Berg", "499.00"))
        self.corrected("498.00", "500.00")
        self.assertEqual(sorted(path.name for path in (self.house / "issued").glob("2025*")), ["2025-2.json", "2025-3.csv", "2025-3.json", "2025.json"])

    def test_form_file_that_was_corrected(self):
        self.corrected("499.00", "500.00")
        self.assertEqual(self.issued("2025-2")["corrects"], "2025.json")

    def test_form_difference_of_a_bill(self):
        self.corrected("510.29", "489.21")
        self.assertEqual([bill["difference"] for bill in self.issued("2025-2")["bills"]], ["-10.29", "+10.79"])

    def test_form_difference_that_is_none(self):
        self.corrected("499.00", "500.00")
        self.assertEqual(self.issued("2025-2")["bills"][1]["difference"], "0.00")

    def test_form_first_line_for_the_bank(self):
        self.corrected("510.29", "489.21")
        self.assertEqual(self.bank()[0], "flat;name;amount")

    def test_form_amount_for_the_bank(self):
        self.corrected("510.20", "489.21")
        self.assertEqual(self.bank()[1:], ["A;Berg;10,20"])

    def test_form_owner_gets_nothing_from_the_bank(self):
        self.corrected("500.40", "499.60", ("A", "(owner)", "2.35"))
        self.assertEqual([line.split(";")[:2] for line in self.bank()[1:]], [["A", "Berg"]])

    def test_form_year_that_was_never_issued(self):
        code, out, err = self.warm("correct", "--year", "2025")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("2025 was never issued", err)
