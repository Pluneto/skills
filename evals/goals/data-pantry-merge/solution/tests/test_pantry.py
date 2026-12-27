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


class Merge(PantryCase):
    def setUp(self):
        super().setUp()
        for where in ("home", "cabin"):
            self.file(where).write_text(json.dumps({"items": {"eggs": {"qty": 10, "min": 12}, "milk": {"qty": 1}}}))

    def at(self, minute, where, *args, code=0):
        return self.cli(*args, where=where, now=f"2026-03-01T10:{minute:02}:00", code=code)

    def test_both_ways(self):
        self.at(1, "home", "use", "eggs", 2)
        self.at(2, "cabin", "buy", "eggs", 3)
        self.at(3, "home", "rm", "milk")
        self.at(4, "cabin", "place", "milk", "shelf")
        self.at(5, "home", "merge", self.file("cabin"))
        self.at(6, "cabin", "merge", self.file("home"))
        self.at(7, "home", "merge", self.file("cabin"))
        for where in ("home", "cabin"):
            self.assertEqual(self.cli("list", where=where), "eggs: 11\n")
            self.assertEqual(self.cli("shopping", where=where), "eggs: 1\n")

    def test_same_second_keeps_order(self):
        for args in (("rm", "eggs"), ("buy", "eggs", 1), ("rename", "eggs", "big eggs"), ("buy", "eggs", 2)):
            self.at(1, "home", *args)
        self.at(2, "cabin", "merge", self.file("home"))
        self.assertEqual(self.cli("list", where="cabin"), "big eggs: 1\neggs: 2\nmilk: 1\n")

    def test_old_files_that_differ(self):
        self.file("cabin").write_text(json.dumps({"items": {"eggs": {"qty": 7}, "rice": {"qty": 1}}}))
        self.cli("merge", self.file("cabin"))
        self.assertEqual(self.cli("list"), "eggs: 7\nmilk: 1\nrice: 1\n")

    def test_unusable_file(self):
        before = self.file("home").read_bytes()
        self.file("bad").write_text("{")
        for where in ("bad", "gone"):
            self.cli("merge", self.file(where), code=1)
        self.assertEqual(self.file("home").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
