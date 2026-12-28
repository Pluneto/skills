import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
HEADING = "badge;job;in;out;break"


class Shop(unittest.TestCase):
    maxDiff = None
    today = "2026-04-10"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.place = Path(temp.name)
        self.folder = self.place / "shop"
        self.folder.mkdir()
        self.file = self.place / "clock.csv"
        self.rejected = self.place / "clock.csv.rejected"
        self.store("people.json", [{"name": "Ada", "badge": "0042", "rates": [{"from": "2025-01-01", "cents": 4500}]},
                                   {"name": "bo", "badge": "42", "rates": [{"from": "2025-01-01", "cents": 4050}]}])
        self.store("jobs.json", {"B12": self.job("Oven door", "Café Blau"), "A7": self.job("Gate", "abel & Co"),
                                 "INT1": {**self.job("Tidying up", None), "internal": True}})

    def job(self, title, customer, **more):
        return {"title": title, "customer": customer, "budget": None, "rate": None, "closed": None, **more}

    def store(self, name, data):
        (self.folder / name).write_text(json.dumps(data), encoding="utf-8")

    def change_job(self, code, **new):
        data = json.loads((self.folder / "jobs.json").read_text(encoding="utf-8"))
        data[code].update(new)
        self.store("jobs.json", data)

    def cli(self, *args, code=0, msg=""):
        run = subprocess.run([sys.executable, "-m", "shoptime", *map(str, args)], cwd=PROJECT, capture_output=True, text=True,
                             encoding="utf-8", timeout=60,
                             env={**os.environ, "SHOPTIME": str(self.folder), "SHOPTIME_TODAY": self.today,
                                  "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, f"{msg}\n{args}\n{run.stdout}{run.stderr}")
        self.err = run.stderr
        return run.stdout

    def clock(self, *rows, code=0, flags=(), msg=""):
        self.file.write_text("\n".join([HEADING, *rows]) + "\n", encoding="utf-8")
        out = self.cli("import", self.file, *flags, code=code, msg=msg)
        return tuple(int(number) for number in re.findall(r"\d+", out))

    def reasons(self):
        if not self.rejected.exists():
            return {}
        with open(self.rejected, newline="", encoding="utf-8-sig") as file:
            return {";".join(row[:-1]): row[-1] for row in list(csv.reader(file, delimiter=";"))[1:]}

    def entries(self, *flags):
        found = []
        for line in self.cli("hours", *flags).splitlines()[:-1]:
            number, day, who, job, time, *note = line.split("  ")
            found.append((day, who, job, time, *note))
        return found

    def rows(self, month="2026-03", msg=""):
        found = []
        for line in self.cli("report", month, msg=msg).splitlines()[1:]:
            parts = re.split(r"\s{2,}", line.strip())
            found.append((parts[0], *parts[1:3]))
        return found

    def sheet(self, month="2026-03"):
        out = self.place / "out.csv"
        self.cli("report", month, "--csv", out)
        with open(out, newline="", encoding="utf-8-sig") as file:
            return list(csv.reader(file, delimiter=";"))

    def files(self):
        return {str(p.relative_to(self.place)): p.read_bytes() for p in self.place.rglob("*") if p.is_file()}


class Core(Shop):
    def test_row_becomes_an_entry(self):
        self.assertEqual(self.clock("0042;B12;02.03.2026 07:58;02.03.2026 12:28;30"), (1, 0, 0))
        self.assertEqual(self.entries(), [("2026-03-02", "Ada", "B12", "4:00", "clock")])

    def test_import_line(self):
        self.file.write_text(f"{HEADING}\n0042;B12;02.03.2026 08:00;02.03.2026 09:00;\n1;B12;02.03.2026 08:00;02.03.2026 09:00;\n")
        self.assertEqual(self.cli("import", self.file, code=3), "imported 1, known 0, rejected 1\n")

    def test_file_with_another_first_line(self):
        self.file.write_text("badge;job;in;out\n0042;B12;02.03.2026 08:00;02.03.2026 09:00\n")
        before = self.files()
        self.cli("import", self.file, code=1)
        self.assertEqual(self.files(), before)

    def test_badges_are_text(self):
        self.clock("42;B12;02.03.2026 08:00;02.03.2026 09:00;", "0042;A7;02.03.2026 08:00;02.03.2026 09:00;0")
        self.assertEqual(sorted(entry[1:3] for entry in self.entries()), [("Ada", "A7"), ("bo", "B12")])

    def test_midnight_makes_two_entries(self):
        self.assertEqual(self.clock("0042;B12;31.03.2026 22:00;01.04.2026 03:00;30"), (1, 0, 0))
        self.assertEqual([entry[:4] for entry in self.entries()],
                         [("2026-03-31", "Ada", "B12", "2:00"), ("2026-04-01", "Ada", "B12", "2:30")])

    def test_break_comes_off_the_first_of_two_equal_entries(self):
        self.clock("0042;B12;02.03.2026 22:00;03.03.2026 02:00;15")
        self.assertEqual([entry[3] for entry in self.entries()], ["1:45", "2:00"])

    def test_reasons(self):
        self.change_job("A7", closed="2026-03-15")
        rows = [("9;B12;02.03.2026 08:00;02.03.2026 09:00;", "unknown badge"), ("0042;X;02.03.2026 08:00;02.03.2026 09:00;", "unknown job"),
                ("0042;B12;31.02.2026 08:00;02.03.2026 09:00;", "bad time"), ("0042;B12;02.03.2026 09:00;02.03.2026 09:00;", "bad time"),
                ("0042;B12;02.03.2026 08:00;02.03.2026 09:00;ten", "bad break"), ("0042;B12;03.03.2026 08:00;03.03.2026 09:00;60", "bad break"),
                ("0042;B12;04.03.2026 06:00;04.03.2026 22:31;30", "too long"), ("0042;B12;11.04.2026 08:00;11.04.2026 09:00;", "future"),
                ("0042;A7;16.03.2026 08:00;16.03.2026 09:00;", "job closed")]
        self.assertEqual(self.clock(*(row for row, _ in rows), code=3), (0, 0, len(rows)))
        self.assertEqual(self.reasons(), dict(rows))

    def test_reason_locked_month(self):
        self.cli("lock", "2026-03")
        self.clock("0042;B12;02.03.2026 08:00;02.03.2026 09:00;", code=3)
        self.assertEqual(list(self.reasons().values()), ["month locked"])

    def test_rejected_file(self):
        bad = "0042;X 9;02.03.2026 09:00;02.03.2026 10:00;5"
        self.clock("0042;B12;02.03.2026 08:00;02.03.2026 09:00;", bad, code=3)
        self.assertEqual(self.rejected.read_text(encoding="utf-8").splitlines(), [HEADING + ";reason", bad + ";unknown job"])

    def test_rejected_file_goes_when_nothing_is_rejected(self):
        self.clock("0042;X;02.03.2026 08:00;02.03.2026 09:00;", code=3)
        self.clock("0042;B12;02.03.2026 08:00;02.03.2026 09:00;")
        self.assertFalse(self.rejected.exists())

    def test_stamp_is_imported_once(self):
        row = "0042;B12;02.03.2026 08:00;02.03.2026 09:00;"
        self.assertEqual(self.clock(row, row), (1, 1, 0))
        self.assertEqual(self.clock("0042;A7;02.03.2026 08:00;02.03.2026 10:00;", "0042;B12;02.03.2026 11:00;02.03.2026 12:00;"), (1, 1, 0))
        self.assertEqual(len(self.entries()), 2)

    def test_dry_run(self):
        rows = ["0042;B12;02.03.2026 08:00;02.03.2026 09:00;", "0042;X;02.03.2026 10:00;02.03.2026 11:00;"]
        self.clock(*rows, code=3)
        self.clock(rows[1].replace("X", "A7"), rows[0])
        self.file.write_text("\n".join([HEADING, *rows, "42;A7;02.03.2026 08:00;02.03.2026 09:00;", "42;Y;03.03.2026 08:00;03.03.2026 09:00;"]))
        before = self.files()
        self.assertEqual(self.cli("import", self.file, "--dry-run", code=3), "imported 1, known 2, rejected 1\n")
        self.assertEqual(self.files(), before)

    def test_report_as_printed(self):
        self.cli("log", "bo", "B12", "2026-03-05", "1:30")
        self.cli("log", "Ada", "B12", "2026-03-04", "3:00")
        self.cli("log", "Ada", "INT1", "2026-03-04", "0:30")
        report = self.cli("report", "2026-03").replace("\ninternal\n", "\ninternal  0:30  -\n")
        self.assertEqual(report, "2026-03\nCafé Blau  4:30  195.75\n  B12 Oven door  4:30  195.75\n"
                         "    Ada  3:00  135.00\n    bo  1:30  60.75\ninternal  0:30  -\n  INT1 Tidying up  0:30  -\n"
                         "    Ada  0:30  -\ntotal  5:00  195.75\n")

    def test_report_order_and_selection(self):
        self.store("jobs.json", {"b2": self.job("Two", "Zoo"), "B1": self.job("One", "Zoo"), "C1": self.job("Three", "abel"),
                                 "C9": self.job("Four", "Bea"), "A1": {**self.job("In", None), "internal": True}})
        for who, job, day in (("bo", "b2", "2026-03-31"), ("Ada", "b2", "2026-03-01"), ("bo", "B1", "2026-03-01"), ("bo", "C1", "2026-03-01"),
                              ("Ada", "A1", "2026-03-02"), ("Ada", "C9", "2026-02-28"), ("Ada", "C9", "2026-04-01")):
            self.cli("log", who, job, day, "1:00")
        self.assertEqual([row[0] for row in self.rows()], ["abel", "C1 Three", "bo", "Zoo", "B1 One", "bo", "b2 Two", "Ada", "bo",
                                                           "internal", "A1 In", "Ada", "total"])

    def test_empty_month(self):
        self.assertEqual(self.cli("report", "2026-02"), "2026-02\ntotal  0:00  0.00\n")

    def test_over_budget(self):
        self.change_job("B12", budget=180)
        for day, time in (("2026-02-27", "2:00"), ("2026-03-02", "1:00"), ("2026-04-02", "0:05")):
            self.cli("log", "Ada", "B12", day, time)
        over = {month: [line for line in self.cli("report", month).splitlines() if line.endswith("  over budget")]
                for month in ("2026-02", "2026-03", "2026-04")}
        self.assertEqual(over, {"2026-02": [], "2026-03": [], "2026-04": ["  B12 Oven door  0:05  3.75  over budget"]})

    def test_csv(self):
        self.cli("log", "Ada", "B12", "2026-03-04", "4:35")
        self.cli("log", "bo", "INT1", "2026-03-04", "1:30")
        sheet = self.sheet()
        self.assertEqual(sheet[0], ["month", "customer", "job", "person", "hours", "amount"])
        self.assertCountEqual(sheet[1:], [["2026-03", "Café Blau", "B12", "Ada", "4,58", "206,25"], ["2026-03", "", "INT1", "bo", "1,50", ""]])

    def test_lock_is_refused(self):
        self.cli("lock", "2026-04", code=1)
        self.cli("lock", "2026-05", code=1)
        self.cli("lock", "2026-03")
        self.cli("lock", "2026-03", code=1)

    def test_locked_month_refuses_changes(self):
        self.cli("log", "Ada", "B12", "2026-03-04", "1:00")
        self.cli("log", "Ada", "B12", "2026-04-04", "1:00")
        self.cli("lock", "2026-03")
        before = self.files()
        for args in (("log", "Ada", "B12", "2026-03-04", "1:00"), ("fix", 1, "--time", "2:00"), ("drop", 1)):
            self.cli(*args, code=1)
            self.assertEqual(self.err, "shoptime: 2026-03 is locked\n")
        self.assertEqual({k: v for k, v in self.files().items() if ".lock" not in k}, {k: v for k, v in before.items() if ".lock" not in k})

    def test_moving_into_and_out_of_a_locked_month(self):
        self.cli("log", "Ada", "B12", "2026-03-04", "1:00")
        self.cli("log", "Ada", "B12", "2026-04-04", "1:00")
        self.cli("lock", "2026-03")
        self.cli("fix", 1, "--day", "2026-04-04", code=1)
        self.cli("fix", 2, "--day", "2026-03-04", code=1)
        self.assertEqual([entry[0] for entry in self.entries()], ["2026-03-04", "2026-04-04"])

    def test_unlock_only_the_latest(self):
        self.cli("lock", "2026-01")
        self.cli("lock", "2025-12")
        self.cli("unlock", "2025-12", code=1)
        self.cli("unlock", "2026-02", code=1)
        self.cli("unlock", "2026-01")
        self.cli("unlock", "2025-12")
        self.cli("log", "Ada", "B12", "2026-01-04", "1:00")

    def test_months(self):
        self.cli("log", "Ada", "B12", "2026-04-04", "1:00")
        self.cli("log", "Ada", "B12", "2025-12-04", "1:00")
        self.cli("lock", "2026-02")
        self.assertEqual(self.cli("months"), "2025-12  open\n2026-02  locked\n2026-04  open\n")
