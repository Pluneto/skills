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


class Hard(Shop):
    def test_imported_time_goes_up_in_steps_of_five(self):
        rule = '"A step that was begun counts ... This goes for every entry, however it gets in."'
        self.clock("0042;B12;02.03.2026 08:00;02.03.2026 09:01;", "0042;A7;03.03.2026 23:58;04.03.2026 01:01;")
        self.assertEqual([entry[3] for entry in self.entries()], ["1:05", "0:05", "1:05"], rule)

    def test_out_at_midnight_is_one_entry(self):
        self.assertEqual(self.clock("0042;B12;31.03.2026 20:00;01.04.2026 00:00;"), (1, 0, 0))
        self.assertEqual([entry[:4] for entry in self.entries()], [("2026-03-31", "Ada", "B12", "4:00")],
                         '"Work past midnight becomes two entries, one for each day."')

    def test_sixteen_hours_are_not_too_long(self):
        rule = '"`too long` (more than 16 hours in all, without the break)"'
        self.assertEqual(self.clock("0042;B12;02.03.2026 06:00;02.03.2026 22:30;30", "0042;B12;03.03.2026 12:00;04.03.2026 04:01;",
                                    code=3, msg=rule), (1, 0, 1), rule)

    def test_row_over_midnight_is_taken_completely_or_not_at_all(self):
        rule = '"A row over midnight is taken completely or not at all."'
        self.cli("lock", "2026-03")
        self.change_job("A7", closed="2026-04-02")
        rows = ["0042;B12;31.03.2026 22:00;01.04.2026 03:00;", "0042;A7;02.04.2026 22:00;03.04.2026 03:00;",
                "0042;B12;10.04.2026 22:00;11.04.2026 03:00;", "0042;B12;08.04.2026 22:00;09.04.2026 03:00;180",
                "0042;B12;07.04.2026 22:00;08.04.2026 03:00;179"]
        self.clock(*rows, code=3)
        self.assertEqual(self.reasons(), dict(zip(rows, ("month locked", "job closed", "future", "bad break"))), rule)
        self.assertEqual([entry[3] for entry in self.entries()], ["2:00", "0:05"], rule)

    def test_stamp_stays_known_after_its_entry_changed(self):
        rule = '"A stamp ... is imported only once, even if I changed or dropped its entry since. Its row then counts as known, whatever else is in it."'
        rows = ["0042;B12;02.03.2026 08:00;02.03.2026 09:00;", "0042;B12;03.03.2026 08:00;03.03.2026 09:00;",
                "0042;B12;04.03.2026 08:00;04.03.2026 09:00;"]
        self.clock(*rows)
        self.cli("drop", 1)
        self.cli("fix", 2, "--day", "2026-02-03", "--note", "moved", "--who", "bo")
        self.cli("person", "badge", "Ada", "77")
        self.cli("lock", "2026-03")
        self.assertEqual(self.clock(*rows[:2], rows[2].replace("B12", "gone"), msg=rule), (0, 3, 0), rule)
        self.assertEqual(len(self.entries()), 2, rule)

    def test_rejected_stamp_can_come_again(self):
        rule = '"A rejected stamp can still be imported later."'
        row = "0042;N1;02.03.2026 08:00;02.03.2026 09:00;"
        self.assertEqual(self.clock(row, row.replace("N1", "B12"), code=3), (1, 0, 1), rule)
        row = "0042;N1;03.03.2026 08:00;03.03.2026 09:00;"
        self.clock(row, code=3)
        self.cli("job", "add", "n1", "New", "--customer", "Zoo")
        self.assertEqual(self.clock(row, msg=rule), (1, 0, 0), rule)
        self.assertEqual(self.entries()[-1][2], "n1", '"Upper and lower case make no difference ... in job codes. We print them as they were added."')

    def test_journal(self):
        rule = '"Every command that changed something adds one line ... Commands that were refused, that only show something, or that had nothing to do add no line."'
        row, bad = "0042;B12;02.03.2026 08:00;02.03.2026 09:00;", "0042;X;02.03.2026 08:00;02.03.2026 09:00;"
        self.clock(row, flags=["--dry-run"])
        self.clock(bad, code=3)
        self.clock(row, bad.replace("08:00", "07:00"), code=3)
        self.clock(row)
        self.sheet()
        self.cli("months")
        self.cli("lock", "2026-04", code=1)
        self.cli("lock", "2026-03")
        self.cli("drop", 1, code=1)
        self.cli("unlock", "2026-03")
        lines = (self.folder / "journal.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual([line.split()[:2] for line in lines],
                         [["2026-04-10", "import"], ["2026-04-10", "lock"], ["2026-04-10", "unlock"]], rule)

    def test_rates(self):
        rule = '"Otherwise it is the rate the person has on the day of the work. ... Amounts are rounded to a cent once for each person and job"'
        self.store("people.json", [{"name": "Ada", "badge": None, "rates": [{"from": "2026-03-10", "cents": 4506}, {"from": "2026-03-20", "cents": 5010}]}])
        self.change_job("A7", rate=6000)
        for job, day, time in (("B12", "2026-03-01", "0:05"), ("B12", "2026-03-19", "0:05"), ("B12", "2026-03-20", "0:05"), ("A7", "2026-03-20", "0:20")):
            self.cli("log", "Ada", job, day, time)
        amounts = {row[0]: row[2] for row in self.rows() if row[0] != "Ada"}
        self.assertEqual(amounts["B12 Oven door"], "11.69", rule)
        self.assertEqual(amounts["A7 Gate"], "20.00", '"The rate of a job counts, if it has one."')

    def test_sums_add_up_what_is_printed(self):
        self.store("people.json", [{"name": name, "badge": None, "rates": [{"from": "2025-01-01", "cents": 4502}]} for name in ("Ada", "bo", "Cy")])
        for name in ("Ada", "bo", "Cy"):
            self.cli("log", name, "B12", "2026-03-01", "0:15")
            self.cli("log", name, "A7", "2026-03-01", "0:15")
        self.assertEqual([row[2] for row in self.rows()], ["33.78", "33.78", "11.26", "11.26", "11.26"] * 2 + ["67.56"],
                         '"Half a cent goes up. Every sum is the sum of the amounts that are printed"')

    def test_internal_job_with_rate_and_budget(self):
        self.change_job("INT1", rate=5000, budget=30)
        self.cli("log", "Ada", "INT1", "2026-03-01", "1:00")
        self.cli("log", "Ada", "B12", "2026-03-01", "1:00")
        lines = self.cli("report", "2026-03").splitlines()
        self.assertEqual(lines[-1], "total  2:00  45.00", '"Internal jobs cost nobody anything, even if somebody gave them a rate."')
        self.assertTrue(lines[-3].endswith("over budget"), '"A job line ends in `  over budget` if all hours of the job ... are more than its budget."')

    def test_old_folder(self):
        rule = '"Our data goes back to 2023." and docs/data.md on the older forms'
        self.store("people.json", [{"name": "Cy", "rate": 45.5}])
        self.store("jobs.json", {"A1": {"title": "Gate", "customer": "Dee", "budget_hours": 1.5}, "A2": {"title": "Sweep", "customer": "-", "budget_hours": None}})
        (self.folder / "hours.jsonl").write_text('{"who": "Cy", "job": "A1", "date": "02.12.2023", "hours": 1.75}\n'
                                                 '{"who": "Cy", "job": "A2", "date": "03.12.2023", "hours": 0.5}\n')
        self.assertEqual(self.cli("months", msg=rule), "2023-12  open\n", rule)
        rows = self.rows("2023-12")
        self.assertEqual(rows[:3], [("Dee", "1:45", "79.63"), ("A1 Gate", "1:45", "79.63"), ("Cy", "1:45", "79.63")], rule)
        self.assertEqual([row[:2] for row in rows[3:5]], [("internal", "0:30"), ("A2 Sweep", "0:30")], rule)
        self.assertIn("over budget", self.cli("report", "2023-12"), rule)
        self.cli("lock", "2023-12", msg=rule)
        self.cli("drop", 2, code=1, msg='"no command can add, change or remove hours in it"')

    def test_locked_report_stays_as_it_was(self):
        rule = '"The report of a locked month stays exactly as it was when I locked it, the CSV too, whatever happens later to rates, names, titles or budgets."'
        self.cli("log", "Ada", "B12", "2026-02-01", "3:00")
        self.cli("log", "Ada", "B12", "2026-03-01", "1:00")
        self.cli("log", "bo", "A7", "2026-03-01", "1:00")
        self.cli("lock", "2026-03")
        before = self.cli("report", "2026-03"), self.sheet()
        for args in (("person", "rename", "Ada", "Zoe"), ("person", "rate", "bo", "99", "--from", "2026-01-01"),
                     ("job", "change", "B12", "--title", "Door", "--customer", "Abe", "--budget", "1:00", "--rate", "10"), ("drop", 1)):
            self.cli(*args)
        self.assertEqual((self.cli("report", "2026-03"), self.sheet()), before, rule)
        self.cli("unlock", "2026-03")
        self.assertEqual([row[0] for row in self.rows()], ["Abe", "B12 Door", "Zoe", "abel & Co", "A7 Gate", "bo", "total"],
                         '"Then its report is up to date again."')
        self.assertEqual(self.rows()[-1][2], "109.00", '"Then its report is up to date again."')

    def test_csv_quotes_text(self):
        rule = '"Text with a semicolon or a quote in it is quoted the way CSV does it." and "have a comma in numbers"'
        self.cli("job", "add", "Q1", "Shelf", "--customer", 'Bar; "Zum Eck"', "--rate", "1234.50")
        self.cli("log", "Ada", "Q1", "2026-03-01", "10:05")
        row = self.sheet()[1]
        self.assertEqual((row[1], row[4:]), ('Bar; "Zum Eck"', ["10,08", "12447,88"]), rule)

    def test_numbers_of_entries_go_on(self):
        rule = '"Numbers of entries are not used again"'
        self.cli("log", "Ada", "B12", "2026-03-01", "1:00")
        self.clock("0042;B12;02.03.2026 22:00;03.03.2026 02:00;", "0042;B12;04.03.2026 08:00;04.03.2026 09:00;")
        self.cli("drop", 4)
        self.assertEqual(self.cli("log", "Ada", "B12", "2026-03-01", "1:00"), "entry 5\n", rule)
        ids = [line.split()[0] for line in self.cli("hours").splitlines()[:-1]]
        self.assertEqual(sorted(ids), ["1", "2", "3", "5"], rule)
