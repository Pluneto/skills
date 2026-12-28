import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Undo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "money.json"
        self.env = {**os.environ, "LEDGER_FILE": str(self.file)}

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "ledger", *args], cwd=PROJECT, capture_output=True, text=True,
                             env=self.env, timeout=60)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout

    def data(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def amounts(self):
        return [e["cents"] for e in self.data()["entries"]]

    def three(self):
        for amount in ("1", "2", "3"):
            self.cli("add", "2026-03-01", amount, "food")

    def by_hand(self, note="by hand"):
        data = self.data()
        data["entries"][0]["note"] = note
        self.file.write_text(json.dumps(data))

    def bank(self):
        file = self.folder / "bank.csv"
        file.write_text("date,amount,text,category\n2026-03-05,3.10,bus,\n2026-03-06,4,shop,food\n")
        return str(file)

    def test_undo_names_the_command(self):
        self.three()
        self.cli("rm", "2")
        self.assertEqual(self.cli("undo"), "undid: rm 2\n")
        self.assertEqual(sorted(self.amounts()), [100, 200, 300])

    def test_undo_several_newest_first(self):
        self.three()
        self.assertEqual(self.cli("undo", "2").splitlines(),
                         ["undid: add 2026-03-01 3 food", "undid: add 2026-03-01 2 food"])
        self.assertEqual(self.amounts(), [100])

    def test_redo_several_restores_same_entries(self):
        self.three()
        entries = self.data()["entries"]
        self.cli("undo", "3")
        self.assertEqual(self.cli("redo", "2").splitlines(),
                         ["redid: add 2026-03-01 1 food", "redid: add 2026-03-01 2 food"])
        self.cli("redo")
        self.assertEqual(self.data()["entries"], entries)

    def test_too_many_steps_change_nothing(self):
        self.three()
        self.cli("undo")
        before = self.data()
        self.cli("undo", "3", code=1)
        self.cli("redo", "2", code=1)
        self.assertEqual(self.data(), before)
        self.cli("undo", "2")

    def test_import_is_one_step(self):
        self.three()
        self.cli("import", self.bank())
        self.assertEqual(len(self.amounts()), 5)
        self.cli("undo")
        self.assertEqual(self.amounts(), [100, 200, 300])

    def test_recat_restores_budget_and_entries(self):
        self.three()
        self.cli("budget", "food", "300")
        self.cli("recat", "food", "groceries")
        self.cli("undo")
        self.assertEqual(self.cli("report", "--month", "2026-03"), "food: 6.00 of 300.00\n")
        self.assertEqual(self.data()["budgets"], {"food": 30000})

    def test_history_lists_undoable_commands(self):
        self.three()
        self.cli("rm", "1")
        self.cli("undo")
        self.assertEqual(self.cli("history").splitlines(),
                         ["add 2026-03-01 3 food", "add 2026-03-01 2 food", "add 2026-03-01 1 food"])

    def test_new_change_drops_undone(self):
        self.three()
        self.cli("undo")
        self.cli("budget", "food", "10")
        self.cli("redo", code=1)
        self.assertEqual(self.amounts(), [100, 200])

    def test_number_of_undone_entry_is_not_given_again(self):
        self.three()
        self.cli("undo", "2")
        self.assertEqual(self.cli("add", "2026-03-02", "9", "bus"), "added 4\n")

    def test_commands_without_effect_are_no_steps(self):
        self.cli("import", self.bank())
        self.cli("import", self.bank())
        self.cli("edit", "1", "--amount", "3.1")
        self.cli("recat", "nothing", "else")
        self.assertEqual(len(self.cli("history").splitlines()), 1)

    def test_command_without_effect_keeps_redo(self):
        self.three()
        self.cli("undo")
        self.cli("edit", "1", "--category", "food")
        self.cli("redo")
        self.assertEqual(self.amounts(), [100, 200, 300])

    def test_failed_command_is_no_step(self):
        self.three()
        self.cli("undo")
        self.cli("rm", "99", code=1)
        self.cli("edit", "1", "--category", "bus", "--date", "2026-99-01", code=1)
        self.cli("redo")
        self.assertEqual(self.amounts(), [100, 200, 300])

    def test_edit_by_hand_blocks_undo(self):
        self.three()
        self.by_hand()
        before = self.file.read_bytes()
        self.cli("undo", code=1)
        self.assertEqual(self.file.read_bytes(), before)

    def test_edit_by_hand_blocks_redo(self):
        self.three()
        self.cli("undo")
        self.by_hand()
        before = self.file.read_bytes()
        self.cli("redo", code=1)
        self.assertEqual(self.file.read_bytes(), before)

    def test_edit_by_hand_survives_undo_of_later_steps(self):
        self.three()
        self.by_hand()
        self.cli("rm", "3")
        self.cli("undo", "2", code=1)
        self.assertEqual(self.amounts(), [100, 200])
        self.cli("undo")
        self.cli("undo", code=1)
        self.assertEqual(self.amounts(), [100, 200, 300])
        self.assertEqual(self.data()["entries"][0]["note"], "by hand")

    def test_history_stops_at_edit_by_hand(self):
        self.three()
        self.by_hand()
        self.cli("rm", "3")
        self.assertEqual(self.cli("history"), "rm 3\n")

    def test_fifty_steps_are_kept(self):
        for number in range(53):
            self.cli("budget", "food", str(number + 1))
        self.assertEqual(len(self.cli("history").splitlines()), 50)
        self.cli("undo", "51", code=1)
        self.cli("undo", "50")
        self.assertEqual(self.data()["budgets"], {"food": 300})

    def test_history_file_name_and_permissions(self):
        self.three()
        history = self.folder / "money.json.history"
        self.assertEqual(history.stat().st_mode & 0o777, 0o600)
        self.file.chmod(0o640)
        self.cli("rm", "1")
        self.assertEqual(history.stat().st_mode & 0o777, 0o640)
        self.cli("undo")
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o640)

    def test_old_file(self):
        entries = [{"id": 7, "date": "2024-01-01", "cents": 100, "category": "food"}]
        self.file.write_text(json.dumps({"entries": entries, "phone": {"seen": 3}}))
        self.cli("recat", "food", "groceries")
        self.cli("add", "2026-03-01", "2", "food")
        self.cli("undo", "2")
        self.assertEqual(self.data()["entries"], entries)
        self.assertEqual(self.data()["phone"], {"seen": 3})
        self.assertEqual(self.cli("add", "2026-03-01", "2", "food"), "added 9\n")

    def test_parallel_commands_are_all_undoable(self):
        command = [sys.executable, "-m", "ledger", "add", "2026-03-01", "1", "food"]
        runs = [subprocess.Popen(command, cwd=PROJECT, env=self.env, stdout=subprocess.DEVNULL) for _ in range(12)]
        self.assertEqual([run.wait(60) for run in runs], [0] * 12)
        self.cli("undo", "12")
        self.assertEqual(self.amounts(), [])

    def test_parallel_undos_each_take_a_step(self):
        for number in range(12):
            self.cli("add", "2026-03-01", str(number + 1), "food")
        command = [sys.executable, "-m", "ledger", "undo"]
        runs = [subprocess.Popen(command, cwd=PROJECT, env=self.env, stdout=subprocess.DEVNULL) for _ in range(8)]
        self.assertEqual([run.wait(60) for run in runs], [0] * 8)
        self.assertEqual(self.amounts(), [100, 200, 300, 400])
