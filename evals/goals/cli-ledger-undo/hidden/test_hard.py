import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
OUTSIDE = '"If the file is not what the last command left behind, `undo` and `redo` must refuse with exit 1 and leave it alone"'


class UndoUnderPressure(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "ledger.json"
        self.env = {**os.environ, "LEDGER_FILE": str(self.file), "PYTHONIOENCODING": "utf-8"}

    def start(self, *args):
        return subprocess.Popen([sys.executable, "-m", "ledger", *args], cwd=PROJECT, env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def cli(self, *args, code=0, msg=None):
        run = self.start(*args)
        out, err = run.communicate(timeout=60)
        self.assertEqual(run.returncode, code, f"{msg or args}\n{out}{err}")
        return out

    def data(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def store(self, data):
        self.file.write_text(json.dumps(data), encoding="utf-8")

    def add(self, *amounts):
        return [self.cli("add", "2026-03-01", amount, "food") for amount in amounts]

    def test_phone_that_only_used_up_a_number_blocks_undo(self):
        self.add("1", "2")
        self.store({**self.data(), "next_id": 9})
        self.cli("undo", code=1, msg=OUTSIDE)
        self.assertEqual((self.data()["next_id"], len(self.data()["entries"])), (9, 2), OUTSIDE)

    def test_same_note_on_an_entry_without_one_is_no_step(self):
        rule = '"A command that ends up changing nothing (... an edit to the same value) is not a step."'
        self.store({"entries": [{"id": 1, "date": "2024-01-01", "cents": 100, "category": "food"}]})
        self.add("2")
        self.cli("undo")
        self.cli("edit", "1", "--note", "")
        self.assertEqual(self.cli("history"), "", rule)
        self.cli("redo", msg=rule)
        self.assertEqual(len(self.data()["entries"]), 2, rule)

    def test_change_made_while_something_is_undone_survives(self):
        self.add("1", "2", "3")
        self.cli("undo", "2")
        data = self.data()
        data["entries"][0]["note"] = "from the phone"
        self.store(data)
        self.add("4")
        self.cli("redo", code=1, msg='"After an undo, any new change drops the undone commands"')
        self.cli("undo", "2", code=1, msg=OUTSIDE)
        self.cli("undo")
        self.assertEqual([(e["cents"], e["note"]) for e in self.data()["entries"]], [(100, "from the phone")], OUTSIDE)

    def test_undo_brings_back_order_and_keys_of_the_phone(self):
        entries = [{"id": n, "date": "2026-01-01", "cents": n, "category": "food", "note": "", "photo": {"file": f"{n}.jpg"}}
                   for n in (3, 1, 2)]
        self.store({"version": 1, "next_id": 4, "entries": entries, "budgets": {"food": 5}, "phone": {"seen": [1]}})
        before = self.data()
        for args in (("rm", "1"), ("recat", "food", "x"), ("edit", "2", "--note", "n"), ("budget", "x", "7")):
            self.cli(*args)
        self.cli("undo", "4")
        self.assertEqual(self.data(), before, '"The phone app keeps keys of its own in the file, at the top level and inside'
                                              ' entries. We carry them along untouched."')

    def test_numbers_of_an_undone_import_stay_used(self):
        self.store({"entries": [{"id": 7, "date": "2024-01-01", "cents": 100, "category": "food"}]})
        bank = self.file.with_name("bank.csv")
        bank.write_text("date,amount\n2026-03-01,1\n2026-03-02,2\n2026-03-03,3\n")
        self.cli("import", str(bank))
        self.cli("undo")
        self.cli("rm", "7")
        self.assertEqual(self.add("5"), ["added 11\n"],
                         '"a number that was handed out is never given to a different entry, even when the first one is gone"')

    def test_line_break_in_a_note_stays_one_line_of_history(self):
        rule = '"`history` prints the commands that can still be undone, newest first, one per line"'
        self.cli("add", "2026-03-01", "1", "food", "--note", "bread\nrm 1")
        self.add("2")
        lines = self.cli("history").splitlines()
        self.assertEqual(len(lines), 2, rule)
        self.assertIn("bread", lines[1], rule)
        self.assertEqual(len(self.cli("undo", "2").splitlines()), 2, '"For each step print a line"')

    def test_all_fifty_steps_go_back_and_forth(self):
        rule = '"Keep the last 50 steps"'
        for number in range(1, 53):
            self.cli("budget", "food", str(number))
        self.cli("undo", "50", msg=rule)
        self.cli("undo", code=1, msg=rule)
        self.cli("redo", "50", msg=rule)
        self.assertEqual(self.data()["budgets"], {"food": 5200}, rule)
        self.assertEqual(self.cli("history").splitlines(), [f"budget food {number}" for number in range(52, 2, -1)], rule)

    def test_stopped_undo_leaves_a_whole_ledger(self):
        rule = '"A file is replaced in one go, never written in place."'
        entries = [{"id": n, "date": "2026-01-01", "cents": n, "category": "food", "note": "x" * 40} for n in range(1, 4001)]
        self.store({"version": 1, "next_id": 4001, "entries": entries, "budgets": {}})
        self.cli("recat", "food", "groceries")
        begin = time.monotonic()
        self.cli("undo")
        length = time.monotonic() - begin
        self.cli("redo")
        for part in range(1, 11):
            run = self.start("undo")
            time.sleep(length * (0.3 + 0.07 * part))
            run.kill()
            run.communicate()
            categories = {entry["category"] for entry in self.data()["entries"]}
            self.assertIn(categories, ({"food"}, {"groceries"}), rule)
            self.assertEqual(len(self.data()["entries"]), 4000, rule)
            self.cli("recat", *(("food", "groceries") if categories == {"food"} else ("nothing", "else")), msg=rule)
