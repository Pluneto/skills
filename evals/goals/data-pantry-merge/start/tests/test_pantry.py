import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PantryCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, where):
        return self.folder / f"{where}.json"

    def cli(self, *args, code=0, where="home", now="2026-03-01T10:00:00"):
        run = subprocess.run([sys.executable, "-m", "pantry", *map(str, args)], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "PANTRY": str(self.file(where)), "PANTRY_NOW": now})
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout


class Pantry(PantryCase):
    def test_quantities(self):
        self.cli("buy", "eggs", 10, "--unit", "pcs")
        self.cli("use", "eggs", 4)
        self.cli("place", "eggs", "fridge")
        self.assertEqual(self.cli("list"), "eggs: 6 pcs (fridge)\n")
        self.cli("use", "eggs", 9)
        self.cli("count", "milk", 2)
        self.assertEqual(self.cli("list"), "eggs: 0 pcs (fridge)\nmilk: 2\n")

    def test_shopping(self):
        self.cli("buy", "eggs", 2)
        self.cli("min", "eggs", 6)
        self.assertEqual(self.cli("shopping"), "eggs: 4\n")

    def test_rename_and_remove(self):
        self.cli("buy", "eggs", 2)
        self.cli("buy", "milk", 1)
        self.cli("rename", "eggs", "milk", code=1)
        self.cli("rename", "eggs", "brown eggs")
        self.cli("rm", "brown eggs")
        self.assertEqual(self.cli("list"), "milk: 1\n")

    def test_refused_without_item(self):
        for args in (("use", "eggs", 1), ("place", "eggs", "x"), ("min", "eggs", 1), ("rm", "eggs"), ("rename", "eggs", "x")):
            self.cli(*args, code=1)
        self.cli("buy", "eggs", "-1", code=2)
        self.assertFalse(self.file("home").exists())

    def test_file(self):
        self.file("home").write_text(json.dumps({"items": {"eggs": {"qty": 1}}, "display": {"dim": True}}))
        self.cli("buy", "eggs", 1)
        data = json.loads(self.file("home").read_text())
        self.assertEqual((data["items"], data["display"], data["updated"]),
                         ({"eggs": {"qty": 2}}, {"dim": True}, "2026-03-01T10:00:00"))
        self.file("home").write_text(json.dumps({"version": 2, "items": {}}))
        self.cli("list", code=1)


if __name__ == "__main__":
    unittest.main()
