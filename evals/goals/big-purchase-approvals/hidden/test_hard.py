import csv
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
OLD = """
CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, role TEXT NOT NULL,
    team TEXT NOT NULL COLLATE NOCASE, gone INTEGER NOT NULL DEFAULT 0);
CREATE TABLE requests (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL REFERENCES people (id),
    team TEXT NOT NULL COLLATE NOCASE, title TEXT NOT NULL, cents INTEGER NOT NULL, status TEXT NOT NULL DEFAULT \"open\",
    asked TEXT NOT NULL, decided TEXT, approved_by TEXT, price INTEGER);
INSERT INTO people (name, role, team) VALUES (\"Ada\", \"member\", \"Stage\"), (\"Bo\", \"head\", \"Stage\"), (\"Tess\", \"treasurer\", \"Office\");
INSERT INTO requests (person_id, team, title, cents, status, asked, decided, approved_by, price) VALUES
    (1, \"Stage\", \"Lamp\", 125000, \"approved\", \"2025-02-01\", \"2025-03-02\", \"Bo\", NULL),
    (1, \"Stage\", \"Rope\", 1250, \"open\", \"2025-02-02\", NULL, NULL, NULL),
    (1, \"Stage\", \"Desk\", 20000, \"bought\", \"2025-02-03\", \"2025-03-03\", \"Tess\", 19000);
PRAGMA user_version = 1;
"""


class Office(unittest.TestCase):
    maxDiff = None
    staffed = None
    crew = (("Tess", "treasurer", "Office"), ("Ada", "member", "Stage"), ("Bo", "head", "Stage"), ("Cy", "head", "Music"),
            ("Dee", "board", "Office"), ("Eli", "board", "Office"), ("Flo", "board", "Office"))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "askbuy.db"
        self.today = "2026-03-10"
        if self.staffed is None:
            self.hire(*self.crew)
            type(self).staffed = self.db.read_bytes()
        self.db.write_bytes(self.staffed)

    def hire(self, *people):
        for name, role, team in people:
            self.cli("Tess", "person", "add", name, "--role", role, "--team", team)

    def start(self, who, *args):
        return subprocess.Popen([sys.executable, "-m", "askbuy", *map(str, args)], cwd=PROJECT, text=True, encoding="utf-8",
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env={**os.environ, "ASKBUY_DB": str(self.db), "ASKBUY_USER": who, "ASKBUY_TODAY": self.today,
                                     "PYTHONIOENCODING": "utf-8"})

    def cli(self, who, *args, code=0, msg=""):
        run = self.start(who, *args)
        out, self.err = run.communicate(timeout=60)
        self.assertEqual(run.returncode, code, f"{msg}\n{who} {args}\n{out}{self.err}")
        return out

    def ask(self, who, amount, *more, title="Ladder"):
        return int(self.cli(who, "ask", title, amount, *more).split()[-1])

    def approve(self, number, *names, msg=""):
        for name in names:
            out = self.cli(name, "approve", number, msg=msg)
        return out.strip()

    def steps(self, number, who="Ada"):
        names = ("head:", "treasurer:", "board:", "approved:", "rejected:")
        return [line.strip() for line in self.cli(who, "show", number).splitlines() if line.strip().startswith(names)]

    def status(self, number, who="Ada"):
        return next(line.split("  ")[-1] for line in self.cli(who, "list").splitlines() if line.startswith(f"{number}  "))

    def todo(self, who, day=None):
        self.today, before = day or self.today, self.today
        found = [int(line.split("  ")[0]) for line in self.cli(who, "todo").splitlines()]
        self.today = before
        return found

    def exported(self, year="2026"):
        self.cli("Tess", "export", year, self.folder / "out.csv")
        with open(self.folder / "out.csv", newline="", encoding="utf-8-sig") as file:
            return {int(row["number"]): row for row in csv.DictReader(file)}


class Hard(Office):
    def test_nobody_approves_twice(self):
        rule = '"The same person can approve a request only once."'
        self.cli("Tess", "deputy", "Bo", "2026-03-01", "2026-03-30")
        number = self.ask("Ada", "500")
        self.approve(number, "Bo")
        self.assertEqual(self.todo("Bo"), [], rule)
        self.cli("Bo", "approve", number, code=1, msg=rule)
        self.cli("Bo", "reject", number, "no", code=1, msg='"Whoever could approve the next step can also `reject` it."')
        self.cli("Tess", "deputy", "--end")
        self.assertEqual(self.approve(number, "Tess"), "1 approved", rule)

    def test_deputy_and_the_own_requests(self):
        rule = '"A deputy can\'t decide on a request of the person they stand for" and "Nobody decides on their own request"'
        self.hire(("Bea", "head", "Stage"), ("Tom", "treasurer", "Office"))
        self.cli("Tess", "deputy", "Ada", "2026-03-01", "2026-03-30")
        self.cli("Bea", "deputy", "Ada", "2026-03-01", "2026-03-30")
        first, second, third = self.ask("Ada", "50"), self.ask("Tess", "500", "--team", "Stage"), self.ask("Bea", "50")
        self.approve(second, "Bo")
        self.assertEqual(self.todo("Ada"), [], rule)
        for number in (first, second, third):
            self.cli("Ada", "approve", number, code=1, msg=rule)

    def test_deputy_passes_nothing_on(self):
        rule = '"can\'t pass the right on"'
        self.cli("Bo", "deputy", "Cy", "2026-03-01", "2026-03-30")
        self.cli("Cy", "deputy", "Eli", "2026-03-01", "2026-03-30")
        stage, music = self.ask("Ada", "50"), self.ask("Ada", "50", "--team", "Music")
        self.assertEqual(self.todo("Eli"), [music], rule)
        self.cli("Eli", "approve", stage, code=1, msg=rule)

    def test_own_right_comes_first(self):
        rule = '"Whoever has the right themselves uses that one and not the one of a deputy."'
        self.cli("Eli", "deputy", "Dee", "2026-03-01", "2026-03-30")
        number = self.ask("Ada", "2000")
        self.approve(number, "Bo", "Tess", "Dee")
        self.assertTrue(self.steps(number)[2].startswith("board: Dee 2026-03-10"), rule)
        self.assertNotIn("for Eli", self.cli("Ada", "log", number), rule)

    def test_deputy_of_somebody_who_left(self):
        rule = '"Who has left can\'t do anything any more, and nobody can do anything in their name. What they did stays."'
        self.hire(("Bea", "head", "Stage"))
        first, second = self.ask("Ada", "500"), self.ask("Ada", "50")
        self.approve(first, "Bea")
        self.cli("Bea", "deputy", "Cy", "2026-03-01", "2026-03-30")
        self.cli("Tess", "person", "leave", "Bea")
        self.assertEqual(self.todo("Cy"), [], rule)
        self.cli("Cy", "approve", second, code=1, msg=rule)
        self.assertEqual(self.approve(first, "Tess"), "1 approved", rule)

    def test_deputy_is_named_everywhere(self):
        rule = '"Everywhere we print who decided, a deputy is `Cy for Bo`."'
        self.cli("Bo", "deputy", "cy", "2026-03-01", "2026-03-30")
        first, second = self.ask("Ada", "500"), self.ask("Ada", "50")
        self.approve(first, "Cy", "Tess")
        self.cli("Cy", "reject", second, "no need")
        self.assertEqual(self.exported()[first]["approved_by"], "Cy for Bo, Tess", rule)
        self.assertIn("rejected: Cy for Bo 2026-03-10 no need", self.steps(second), rule)
        self.assertIn("2026-03-10  Cy for Bo  approve 1", self.cli("Ada", "log", first).splitlines(), rule)

    def test_log(self):
        rule = '"`log` has a line for every change ... with amounts written in full ... A command that is refused ... leaves nothing in the log."'
        before = len(self.cli("Ada", "log").splitlines())
        number = self.ask("Ada", "50")
        self.cli("Tess", "budget", "stage", "2026", "40.5")
        self.cli("Bo", "approve", number, code=1)
        self.cli("Ada", "change", number, "40")
        self.cli("Bo", "deputy", "Cy", "2026-03-11", "2026-03-12")
        self.cli("Bo", "deputy", "Ada", "2026-03-11", "2026-03-12", code=1)
        self.cli("Bo", "deputy", "--end")
        self.cli("Ada", "withdraw", number)
        self.cli("Ada", "withdraw", number, code=1)
        lines = [line.split("  ", 1)[1].casefold() for line in self.cli("Ada", "log").splitlines()[before:]]
        lines[4] = lines[4].replace("deputy end", "deputy --end")
        self.assertEqual(lines, ["ada  ask 1 50.00", "tess  budget stage 2026 40.50", "ada  change 1 40.00",
                                 "bo  deputy cy 2026-03-11 2026-03-12", "bo  deputy --end", "ada  withdraw 1"], rule)

    def test_lower_amount_leaves_spare_approvals_out(self):
        rule = '"the approvals stay and count for the steps the new amount needs" and "In `approved_by` is everybody whose approval counts"'
        number = self.ask("Ada", "2000")
        self.approve(number, "Bo", "Tess", "Dee")
        self.assertEqual(self.cli("Ada", "change", number, "900").strip(), "1 approved", rule)
        self.assertEqual(self.steps(number), ["head: Bo 2026-03-10", "treasurer: Tess 2026-03-10"], '"`show 12` has a line for each step"')
        self.assertEqual(self.exported()[number]["approved_by"], "Bo, Tess", rule)

    def test_change_that_would_go_over_the_budget(self):
        rule = '"Whatever would make a request approved is refused if the team would go over its budget ... The request stays as it was before the command."'
        number = self.ask("Ada", "500")
        self.approve(number, "Bo")
        self.cli("Tess", "budget", "Stage", "2026", "80")
        self.cli("Ada", "change", number, "100", code=1, msg=rule)
        self.assertEqual(self.err, "askbuy: over budget by 20.00\n", rule)
        lines = self.cli("Ada", "show", number).splitlines()
        self.assertEqual((lines[0], lines[2:]), ("1 Ladder  500.00  open", ["head: Bo 2026-03-10", "treasurer: waiting"]), rule)
        self.assertEqual(self.cli("Ada", "change", number, "80").strip(), "1 approved", rule)

    def test_what_a_budget_counts(self):
        self.cli("Tess", "budget", "STAGE", "2026", "100")
        self.today = "2025-12-31"
        old = self.ask("Ada", "90")
        self.today = "2026-01-02"
        first, second = self.ask("Ada", "90"), self.ask("Ada", "80", "--team", "Music")
        self.approve(first, "Bo")
        self.approve(old, "Bo", msg='"for the year in which it was asked"')
        self.approve(second, "Cy", msg='"if the team would go over its budget"')
        self.cli("Ada", "change", first, "95")
        self.assertEqual(self.approve(first, "Bo", msg="a changed request does not count twice"), "2 approved")
        self.cli("Ada", "bought", first, "104.50", msg='"`bought` is refused if the price is more than 10% above the approved amount"')
        line = self.cli("Ada", "budgets", "2026").strip().split("  ")
        self.assertEqual((line[0].casefold(), line[1:]), ("stage", ["100.00", "104.50", "-4.50"]), '"bought ones with their price"')

    def test_last_approvals_at_the_same_moment(self):
        rule = '"A command reads what it decides on and writes the result in one transaction" and the budget'
        self.hire(("Bea", "head", "Stage"))
        self.cli("Tess", "budget", "Stage", "2026", "100")
        numbers = [self.ask("Ada", "60") for _ in range(6)]
        runs = [self.start(who, "approve", number) for number, who in zip(numbers, ("Bo", "Bea") * 3)]
        for run in runs:
            run.communicate(timeout=60)
        self.assertEqual(sorted(run.returncode for run in runs), [0, 1, 1, 1, 1, 1], rule)
        self.assertEqual(self.cli("Ada", "budgets", "2026"), "Stage  100.00  60.00  40.00\n", rule)

    def old(self):
        for file in self.folder.glob("askbuy.db*"):
            file.unlink()
        with closing(sqlite3.connect(self.db)) as con:
            con.executescript(OLD.replace('"', "'"))

    def test_old_database(self):
        rule = '"What was approved, rejected or bought stays that way, and `show` prints an old approval as `approved: Bo 2025-03-02`."'
        self.old()
        self.assertEqual([line.split("  ")[-1] for line in self.cli("Ada", "list").splitlines()], ["approved", "open", "bought"], rule)
        self.assertEqual((self.steps(1), self.steps(3)), (["approved: Bo 2025-03-02"], ["approved: Tess 2025-03-03"]), rule)
        self.assertEqual((self.steps(2), self.todo("Bo")), (["head: waiting"], [2]), '"What is open starts with the first step."')
        self.assertEqual(self.exported("2025")[1]["approved_by"], "Bo", '"In `approved_by` is everybody whose approval counts"')

    def test_old_requests_in_new_commands(self):
        self.old()
        self.cli("Tess", "budget", "Stage", "2025", "1500")
        self.assertEqual(self.cli("Ada", "budgets", "2025"), "Stage  1500.00  1440.00  60.00\n",
                         '"Approved requests count with their amount, bought ones with their price."')
        self.assertEqual(self.cli("Ada", "change", 1, "1300").strip(), "1 waits for head", '"With a higher amount all approvals are gone and it starts again."')
        self.assertEqual(self.steps(1)[0], "head: waiting", '"With a higher amount all approvals are gone"')
        self.cli("Ada", "bought", 1, "1300", code=1, msg='"only if it was approved"')

    def test_withdrawn_in_the_lists(self):
        rule = '"Its status is then `withdrawn`."'
        number = self.ask("Ada", "50")
        self.cli("Ada", "withdraw", number)
        self.assertEqual(len(self.cli("Bo", "list", "--status", "withdrawn", msg=rule).splitlines()), 1, rule)
        self.assertEqual((self.exported()[number]["status"], self.todo("Bo")), ("withdrawn", []), rule)
