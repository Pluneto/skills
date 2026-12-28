import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class LedgerCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "ledger.json"

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "ledger", *args], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "LEDGER_FILE": str(self.file)})
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout

    def data(self):
        return json.loads(self.file.read_text())


class Ledger(LedgerCase):
    def test_add_and_list(self):
        self.cli("add", "2026-03-01", "12.5", "food", "--note", "market")
        self.assertEqual(self.cli("list"), "   1  2026-03-01       12.50  food  market\n")

    def test_numbers_are_not_reused(self):
        self.cli("add", "2026-03-01", "1", "food")
        self.cli("rm", "1")
        self.assertEqual(self.cli("add", "2026-03-01", "2", "food"), "added 2\n")

    def test_old_file(self):
        self.file.write_text(json.dumps({"entries": [
            {"id": 7, "date": "2024-01-01", "cents": 100, "category": "food"}]}))
        self.assertEqual(self.cli("add", "2026-03-01", "1", "food"), "added 8\n")

    def test_import_skips_known_rows(self):
        bank = self.folder / "bank.csv"
        bank.write_text("date,amount,text,category\n2026-03-01,3.10,bus,\n2026-03-02,4,shop,food\n")
        self.assertEqual(self.cli("import", str(bank)), "imported 2\n")
        self.assertEqual(self.cli("import", str(bank)), "imported 0\n")

    def test_recat_moves_budget(self):
        self.cli("add", "2026-03-01", "5", "food")
        self.cli("budget", "food", "300")
        self.cli("recat", "food", "groceries")
        self.assertEqual(self.cli("report", "--month", "2026-03"), "groceries: 5.00 of 300.00\n")

    def test_permissions_are_kept(self):
        self.cli("add", "2026-03-01", "5", "food")
        self.file.chmod(0o640)
        self.cli("add", "2026-03-01", "6", "food")
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o640)

    def test_errors(self):
        self.cli("rm", "9", code=1)
        self.cli("add", "2026-13-01", "5", "food", code=1)
        self.cli("nonsense", code=2)


class Undo(LedgerCase):
    def setUp(self):
        super().setUp()
        for amount in ("1", "2", "3"):
            self.cli("add", "2026-03-01", amount, "food")

    def test_undo_and_redo(self):
        after = self.data()
        self.assertEqual(self.cli("undo", "2"), "undid: add 2026-03-01 3 food\nundid: add 2026-03-01 2 food\n")
        self.assertEqual(self.cli("history"), "add 2026-03-01 1 food\n")
        self.cli("redo", "2")
        self.assertEqual(self.data(), after)

    def test_undo_keeps_numbers_taken(self):
        self.cli("undo")
        self.assertEqual(self.cli("add", "2026-03-01", "4", "food"), "added 4\n")
        self.cli("redo", code=1)

    def test_too_many(self):
        self.cli("undo", "4", code=1)
        self.assertEqual(len(self.data()["entries"]), 3)

    def test_outside_change_is_protected(self):
        data = self.data()
        data["entries"][0]["note"] = "by hand"
        self.file.write_text(json.dumps(data))
        self.cli("undo", code=1)
        self.cli("rm", "3")
        self.cli("undo")
        self.cli("undo", code=1)
        self.assertEqual(self.data()["entries"][0]["note"], "by hand")

    def test_nothing_changed_is_no_step(self):
        self.cli("undo")
        self.cli("edit", "1", "--amount", "1.00")
        self.cli("redo")
        self.assertEqual(len(self.data()["entries"]), 3)


if __name__ == "__main__":
    unittest.main()
