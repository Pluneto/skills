import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import warm

PROJECT = Path(__file__).resolve().parent.parent


class WarmTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.house = Path(temp.name) / "house"
        self.build([("A", 50, ["m1"], [("Berg", "2020-01-01", None)]), ("B", 50, ["m2"], [("Lund", "2020-01-01", None)])],
                   ["2024-12-31;m1;1000", "2024-12-31;m2;500", "2025-12-31;m1;4000", "2025-12-31;m2;1500"])

    def build(self, flats, readings, costs="1000.00"):
        self.house.mkdir(exist_ok=True)
        (self.house / "house.json").write_text(json.dumps({
            "flats": [{"id": name, "area": area, "meters": [{"id": meter} for meter in meters],
                       "tenancies": [{"name": who, "from": first, "to": last} for who, first, last in people]} for name, area, meters, people in flats],
            "years": [{"name": "2025", "from": "2025-01-01", "to": "2025-12-31", "costs": {"gas": costs}}]}))
        (self.house / "readings.csv").write_text("date;meter;value\n" + "\n".join(readings) + "\n")

    def warm(self, *args):
        run = subprocess.run([sys.executable, "-m", "warm", args[0], str(self.house), *args[1:]], capture_output=True, text=True, cwd=PROJECT, timeout=60)
        return run.returncode, run.stdout, run.stderr


class Bills(WarmTest):
    def test_half_the_house_each(self):
        found = warm.bills(warm.load(self.house), "2025")
        self.assertEqual([(bill.flat, bill.name) for bill in found], [("A", "Berg"), ("B", "Lund")])
        self.assertAlmostEqual(found[0].total, Decimal("675"), delta=1)
        self.assertAlmostEqual(found[1].total, Decimal("325"), delta=1)

    def test_empty_flat(self):
        self.build([("A", 50, ["m1"], [("Berg", "2020-01-01", "2025-06-30")])], ["2024-12-31;m1;1000", "2025-06-30;m1;2000", "2025-12-31;m1;2000"])
        self.assertEqual([bill.name for bill in warm.bills(warm.load(self.house), "2025")], ["Berg", "(owner)"])

    def test_replaced_meter(self):
        self.build([("A", 50, ["m1", "m3"], [("Berg", "2020-01-01", None)])],
                   ["2024-12-31;m1;1000", "2025-07-01;m1;2000", "2025-07-01;m3;10", "2025-12-31;m3;1010"])
        self.assertAlmostEqual(warm.bills(warm.load(self.house), "2025")[0].kwh, 2000, delta=10)

    def test_unknown_year(self):
        self.assertRaises(warm.WarmError, warm.bills, warm.load(self.house), "1999")


class Commands(WarmTest):
    def test_bills_and_compare(self):
        code, out, _ = self.warm("bills", "--year", "2025")
        self.assertEqual((code, len(out.splitlines())), (0, 2))
        self.assertTrue(out.startswith("A  Berg  "))
        self.assertTrue(self.warm("bills")[1].startswith("== 2025 ==\nA  Berg  "))
        self.assertTrue(self.warm("compare", "2025", "2025")[1].startswith("A  67"))

    def test_use(self):
        lines = self.warm("use", "--year", "2025")[1].splitlines()
        self.assertEqual(len(lines), 24)
        self.assertEqual(lines[3], "A  2025-04  247 kWh")

    def test_issue_once(self):
        self.assertEqual(self.warm("issue", "--year", "2025"), (0, "issued 2025\n", ""))
        data = json.loads((self.house / "issued" / "2025.json").read_text())
        self.assertEqual((data["year"], [bill["name"] for bill in data["bills"]]), ("2025", ["Berg", "Lund"]))
        self.assertEqual(self.warm("issue", "--year", "2025")[0], 1)

    def test_check(self):
        self.assertEqual(self.warm("check"), (0, "", ""))
        self.build([("A", 50, ["m1"], [("Berg", "2020-01-01", "2025-06-30"), ("Lund", "2025-06-01", None)])],
                   ["2024-12-31;m1;1000", "2025-06-30;m1;900", "2025-12-31;m1;90000"])
        code, out, _ = self.warm("check")
        self.assertEqual((code, [line.split(": ")[0] for line in out.splitlines()]), (1, ["A", "A", "A"]))
        self.assertEqual(self.warm("bills", "--year", "2025"), (1, "", out))

    def test_the_house_we_have(self):
        shutil.copytree(PROJECT / "house", self.house, dirs_exist_ok=True)
        self.assertEqual(self.warm("check"), (0, "", ""))
        self.assertEqual(self.warm("bills")[0], 0)


class Causes(WarmTest):
    def move(self, unit="kWh", readings=()):
        self.build([("A", 50, ["m1"], [("Berg", "2020-01-01", "2025-01-31"), ("Lund", "2025-02-01", None)]), ("B", 25, ["m2"], [("Holm", "2020-01-01", None)])],
                   readings or ["2024-12-31;m1;1,000", "2025-12-31;m1;4,650", "2024-12-31;m2;0", "2025-12-31;m2;365"], "999.99")
        data = json.loads((self.house / "house.json").read_text())
        data["flats"][0]["meters"][0]["unit"] = unit
        data["years"].insert(0, {"name": "2024", "from": "2024-01-01", "to": "2024-12-31", "costs": {"gas": "10.00"}})
        (self.house / "house.json").write_text(json.dumps(data))

    def test_days_units_and_cents(self):
        self.move("MWh")
        house = warm.load(self.house)
        for _ in range(2):
            found = warm.bills(house, "2025")
            self.assertEqual([(bill.name, bill.days, bill.kwh) for bill in found], [("Berg", 31, 310), ("Lund", 334, 3340), ("Holm", 365, 365)])
            self.assertEqual(sum(bill.total for bill in found), Decimal("999.99"))

    def test_months(self):
        self.move("MWh")
        self.assertEqual(self.warm("use", "--year", "2025")[1].splitlines()[:2], ["A  2025-01  310 kWh", "A  2025-02  280 kWh"])

    def test_check_knows_units_and_shared_days(self):
        self.move("MWh", ["2024-12-31;m1;1,000", "2025-12-31;m1;4650", "2025-12-31;m2;1"])
        self.assertEqual(self.warm("check")[0], 1)
        self.build([("A", 50, ["m1"], [("Berg", "2020-01-01", "2025-06-30"), ("Lund", "2025-06-30", None)])], ["2024-12-31;m1;1", "2025-12-31;m1;2"])
        self.assertEqual(self.warm("check")[0], 1)

    def test_correct(self):
        self.assertEqual(self.warm("correct", "--year", "2025")[0], 1)
        self.warm("issue", "--year", "2025")
        self.assertEqual(self.warm("correct", "--year", "2025"), (0, "nothing to correct\n", ""))
        path = self.house / "issued" / "2025.json"
        data = json.loads(path.read_text())
        data["bills"][0]["total"] = "670.00"
        data["bills"].append({"flat": "B", "name": "(owner)", "days": 1, "kwh": 0, "total": "5.00"})
        path.write_text(json.dumps(data))
        self.assertEqual(self.warm("correct", "--year", "2025")[1], "A  Berg  670.00 -> 675.00  +5.00\nB  (owner)  5.00 -> 0.00  -5.00\nsum  1000.00 -> 1000.00  0.00\n")
        self.assertEqual(path.with_name("2025-2.csv").read_text(), "flat;name;amount\n")
        self.assertEqual(json.loads(path.read_text()), data)
        self.assertEqual(self.warm("correct", "--year", "2025")[1], "nothing to correct\n")
        right = json.loads(path.with_name("2025-2.json").read_text())
        self.assertEqual((right["corrects"], [bill["difference"] for bill in right["bills"]]), ("2025.json", ["+5.00", "0.00"]))
        data["bills"][0]["total"] = "675.79"
        path.with_name("2025-2.json").write_text(json.dumps(data))
        self.warm("correct", "--year", "2025")
        self.assertEqual(path.with_name("2025-3.csv").read_text(), "flat;name;amount\nA;Berg;0,79\n")
