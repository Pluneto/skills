import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class RainTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def rain(self, command, *args):
        run = subprocess.run([sys.executable, "-m", "rain", command, str(self.folder / "rain.json"), *map(str, args)],
                             capture_output=True, text=True, cwd=PROJECT, timeout=60)
        return run.returncode, run.stdout, run.stderr

    def file(self, name, text):
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return path

    def sheet(self, name="mill.csv", number=1, place="Mill", rows=(("2026-03-07", "4,5"), ("2026-03-08", "0"))):
        return self.file(name, f"gauge;{number}\nplace;{place}\n" + "".join(f"{day};{amount}\n" for day, amount in rows))

    def water(self, name="weir.txt", number=2, place="Weir", rain=((12, 250), (13, 100))):
        lines, amounts = [f"# gauge {number} {place}"], dict(rain)
        for hour in range(1, 25):
            moment = datetime(2026, 3, 6, 7) + timedelta(hours=hour)
            lines.append(f"{moment:%Y-%m-%d %H:%M} {amounts.get(hour, 0)}")
        return self.file(name, "\n".join(lines) + "\n")

    def station(self, name="harbour.json", number=3, place="Harbour", unit="mm", rain=((12, 2.5),)):
        counter, amounts, value = [], dict(rain), 10
        for hour in range(25):
            value += amounts.get(hour, 0)
            counter.append([f"{datetime(2026, 3, 6, 6) + timedelta(hours=hour):%Y-%m-%dT%H:%M:%SZ}", value])
        return self.file(name, json.dumps({"station": number, "place": place, "unit": unit, "counter": counter}))


class Reading(RainTest):
    def test_sheet(self):
        self.assertEqual(self.rain("read", self.sheet()), (0, "read mill.csv: 2 days\n", ""))
        self.assertEqual(self.rain("days", "--month", "2026-03")[1], "Mill  2026-03-06  4.5 mm\nMill  2026-03-07  0.0 mm\n")

    def test_water(self):
        self.rain("read", self.water())
        self.assertIn("Weir  2026-03-06  3.5 mm\n", self.rain("days", "--month", "2026-03")[1])

    def test_station(self):
        self.rain("read", self.station(), self.station("east.json", 4, "East", "in", ((12, 1),)))
        out = self.rain("days", "--month", "2026-03")[1]
        self.assertIn("Harbour  2026-03-06  2.5 mm\n", out)
        self.assertIn("East  2026-03-06  25.4 mm\n", out)

    def test_other_files_are_read_as_well(self):
        code, out, err = self.rain("read", self.file("a.pdf", ""), self.folder / "none.csv", self.file("b.txt", "x"), self.sheet())
        self.assertEqual((code, out, len(err.splitlines())), (1, "read mill.csv: 2 days\n", 3))


class Places(RainTest):
    def test_mean_of_a_place(self):
        self.rain("read", self.sheet(), self.water(place="Mill"))
        self.assertIn("Mill  2026-03-06  4.0 mm\n", self.rain("days", "--month", "2026-03", "--place", "Mill")[1])

    def test_months_and_peaks(self):
        self.rain("read", self.sheet(rows=[("2026-04-01", "2"), ("2026-04-02", "3"), ("2026-04-03", "1,5")]), self.water())
        self.assertTrue(self.rain("months", "--year", "2026")[1].startswith("Mill  2026-03  2.0 mm  1 days\nMill  2026-04  4.5 mm  2 days\nWeir  2026-03  3.5 mm"))
        self.assertEqual(self.rain("peaks", "--year", "2026")[1], "Weir  2026-03-06  2.5 mm\n")
        self.assertEqual(self.rain("months", "--year", "2025")[1], "")
        self.assertEqual(self.rain("months", "--year", "x")[0], 2)
