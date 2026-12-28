import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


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


class Core(Office):
    def test_up_to_a_hundred(self):
        number = self.ask("Ada", "100")
        for who in ("Ada", "Cy", "Tess", "Dee"):
            self.cli(who, "approve", number, code=1)
        self.assertEqual(self.cli("Bo", "approve", number), "1 approved\n")
        self.assertEqual(self.status(number), "approved")

    def test_up_to_a_thousand(self):
        number = self.ask("Ada", "1000")
        self.cli("Tess", "approve", number, code=1)
        self.assertEqual(self.cli("Bo", "approve", number), "1 waits for treasurer\n")
        self.cli("Dee", "approve", number, code=1)
        self.assertEqual((self.status(number), self.approve(number, "Tess")), ("open", "1 approved"))

    def test_more_than_a_thousand(self):
        number = self.ask("Ada", "1000.01")
        self.approve(number, "Bo")
        self.assertEqual(self.cli("Tess", "approve", number), "1 waits for board\n")
        self.assertEqual(self.approve(number, "Dee"), "1 waits for board")
        self.assertEqual(self.approve(number, "Flo"), "1 approved")

    def test_just_above_a_hundred(self):
        self.assertEqual(self.approve(self.ask("Ada", "100.01"), "Bo"), "1 waits for treasurer")

    def test_step_of_the_only_head_falls_away(self):
        number = self.ask("Bo", "500")
        self.assertEqual(self.approve(number, "Tess"), "1 approved")
        self.assertEqual(self.steps(number), ["treasurer: Tess 2026-03-10"])

    def test_board_decides_when_no_step_is_left(self):
        number = self.ask("Bo", "50")
        self.cli("Tess", "approve", number, code=1)
        self.assertEqual(self.approve(number, "Eli"), "1 approved")

    def test_other_head_of_the_team(self):
        self.hire(("Bea", "head", "stage"))
        number = self.ask("Bo", "50")
        self.cli("Eli", "approve", number, code=1)
        self.assertEqual(self.approve(number, "Bea"), "1 approved")

    def test_reject_only_when_it_is_your_step(self):
        number = self.ask("Ada", "500")
        self.cli("Tess", "reject", number, "no", code=1)
        self.approve(number, "Bo")
        self.cli("Bo", "reject", number, "no", code=1)
        self.cli("Tess", "reject", number, "too much")
        self.assertEqual(self.status(number), "rejected")
        self.assertIn("rejected: Tess 2026-03-10 too much", self.steps(number))

    def test_deputy_days(self):
        self.cli("Bo", "deputy", "Cy", "2026-03-11", "2026-03-12")
        number = self.ask("Ada", "50")
        self.assertEqual([self.todo("Cy", f"2026-03-{day}") for day in (10, 11, 12, 13)], [[], [number], [number], []])
        self.cli("Cy", "approve", number, code=1)
        self.today = "2026-03-12"
        self.assertEqual(self.approve(number, "Cy"), "1 approved")
        self.assertEqual(self.steps(number), ["head: Cy for Bo 2026-03-12"])

    def test_one_deputy_on_a_day(self):
        self.cli("Bo", "deputy", "Cy", "2026-03-11", "2026-03-12")
        self.cli("Bo", "deputy", "Ada", "2026-03-12", "2026-03-20", code=1)
        self.cli("Bo", "deputy", "Ada", "2026-03-01", "2026-03-30", code=1)
        self.cli("Bo", "deputy", "Ada", "2026-03-13", "2026-03-20")
        self.cli("Tess", "deputy", "Ada", "2026-03-12", "2026-03-20")

    def test_end_of_a_deputy(self):
        self.ask("Ada", "50")
        self.cli("Bo", "deputy", "Cy", "2026-03-09", "2026-03-12")
        self.cli("Bo", "deputy", "Eli", "2026-03-14", "2026-03-15")
        self.cli("Bo", "deputy", "--end")
        self.assertEqual((self.todo("Cy"), self.todo("Eli", "2026-03-14")), ([], []))
        self.cli("Bo", "deputy", "Ada", "2026-03-09", "2026-03-09", code=1)
        self.cli("Bo", "deputy", "Dee", "2026-03-10", "2026-03-20")
        self.assertEqual(self.todo("Dee"), [1])

    def test_higher_amount_starts_again(self):
        number = self.ask("Ada", "50")
        self.approve(number, "Bo")
        self.assertEqual(self.cli("Ada", "change", number, "60"), "1 waits for head\n")
        self.assertEqual((self.status(number), self.steps(number)), ("open", ["head: waiting"]))
        self.assertEqual(self.approve(number, "Bo"), "1 approved")

    def test_lower_amount_can_be_enough(self):
        number = self.ask("Ada", "500")
        self.approve(number, "Bo")
        self.assertEqual(self.cli("Ada", "change", number, "100.01"), "1 waits for treasurer\n")
        self.assertEqual(self.cli("Ada", "change", number, "100"), "1 approved\n")
        self.assertEqual((self.status(number), self.steps(number)), ("approved", ["head: Bo 2026-03-10"]))

    def test_only_the_asker_changes_and_withdraws(self):
        number = self.ask("Ada", "50")
        for who in ("Bo", "Tess", "Dee"):
            self.cli(who, "change", number, "40", code=1)
            self.cli(who, "withdraw", number, code=1)
        self.cli("Bo", "reject", number, "no")
        self.cli("Ada", "change", number, "40", code=1)
        self.cli("Ada", "withdraw", number, code=1)

    def test_withdraw(self):
        number = self.ask("Ada", "50")
        self.cli("Ada", "withdraw", number)
        self.assertEqual(self.status(number), "withdrawn")
        self.cli("Bo", "approve", number, code=1)
        self.cli("Ada", "change", number, "40", code=1)
        number = self.ask("Ada", "50")
        self.approve(number, "Bo")
        self.cli("Ada", "withdraw", number)
        self.cli("Ada", "bought", number, "50", code=1)

    def test_budget(self):
        self.cli("Tess", "budget", "Stage", "2026", "100")
        self.approve(self.ask("Ada", "60"), "Bo")
        number = self.ask("Ada", "52.50")
        self.cli("Bo", "approve", number, code=1)
        self.assertEqual(self.err, "askbuy: over budget by 12.50\n")
        self.assertEqual(self.steps(number), ["head: waiting"])
        self.cli("Tess", "budget", "Stage", "2026", "112.50")
        self.assertEqual(self.approve(number, "Bo"), "2 approved")

    def test_who_sets_budgets(self):
        for who in ("Ada", "Bo", "Dee"):
            self.cli(who, "budget", "Stage", "2026", "100", code=1)
        self.assertEqual(self.cli("Ada", "budgets", "2026"), "")

    def test_budgets(self):
        self.cli("Tess", "budget", "Stage", "2026", "1000")
        self.cli("Tess", "budget", "Music", "2026", "50")
        self.cli("Tess", "budget", "Music", "2025", "70")
        self.approve(self.ask("Ada", "80"), "Bo")
        self.approve(self.ask("Ada", "70"), "Bo")
        self.cli("Ada", "bought", 2, "66.40")
        self.ask("Ada", "20")
        self.assertEqual(self.cli("Ada", "budgets", "2026"), "Music  50.00  0.00  50.00\nStage  1000.00  146.40  853.60\n")

    def test_price_far_above_the_amount(self):
        for amount, price in (("66.60", "73.26"), ("10.05", "11.05")):
            number = self.ask("Ada", amount)
            self.approve(number, "Bo")
            self.cli("Ada", "bought", number, f"{float(price) + 0.01:.2f}", code=1)
            self.assertEqual(self.status(number), "approved")
            self.cli("Ada", "bought", number, price)

    def test_todo_as_printed(self):
        self.today = "2026-03-02"
        self.ask("Ada", "250")
        self.today = "2026-03-01"
        self.ask("Ada", "20", title="Rope")
        self.today = "2026-03-03"
        self.ask("Cy", "20")
        self.today = "2026-03-10"
        self.assertEqual(self.cli("Bo", "todo"), "2  2026-03-01  Ada  Rope  20.00\n1  2026-03-02  Ada  Ladder  250.00\n")
        self.cli("Bo", "deputy", "Eli", "2026-03-10", "2026-03-10")
        self.assertEqual(self.cli("Eli", "todo"), "2  2026-03-01  Ada  Rope  20.00  for Bo\n1  2026-03-02  Ada  Ladder  250.00  for Bo\n"
                                                  "3  2026-03-03  Cy  Ladder  20.00\n")

    def test_todo_follows_the_steps(self):
        number = self.ask("Ada", "2000")
        found = []
        for who in ("Bo", "Tess", "Dee"):
            found.append([name for name in ("Ada", "Bo", "Cy", "Tess", "Dee", "Eli") if self.todo(name) == [number]])
            self.approve(number, who)
        found.append([name for name in ("Bo", "Tess", "Dee", "Eli") if self.todo(name) == [number]])
        self.assertEqual(found, [["Bo"], ["Tess"], ["Dee", "Eli"], ["Eli"]])

    def test_show_has_a_line_for_each_step(self):
        number = self.ask("Ada", "2000")
        self.approve(number, "Bo")
        lines = self.cli("Ada", "show", number).splitlines()
        self.assertEqual(lines[:4], ["1 Ladder  2000.00  open", "asked by Ada for Stage on 2026-03-10", "head: Bo 2026-03-10", "treasurer: waiting"])
        self.assertIn(lines[4:], (["board: waiting"], ["board: waiting"] * 2))
