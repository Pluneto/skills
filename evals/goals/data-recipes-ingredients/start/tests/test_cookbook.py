import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PANCAKES = {"title": "Pancakes", "serves": 4, "ingredients": ["2 cups flour", "3 eggs"], "steps": ["Mix.", "Fry."]}
PIE = {"version": 2, "title": "Pie", "serves": 6, "photo": "pie.jpg", "steps": ["Bake."],
       "ingredients": [{"group": "Crust", "items": ["200 g flour"]}, {"group": None, "items": ["salt"]}]}


class CookbookCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.write("pancakes", PANCAKES)
        self.write("pie", PIE)

    def write(self, name, recipe):
        (self.folder / f"{name}.json").write_text(json.dumps(recipe), encoding="utf-8")

    def read(self, name):
        return json.loads((self.folder / f"{name}.json").read_text(encoding="utf-8"))

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "cookbook", *args], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "COOKBOOK": str(self.folder)})
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout


class Cookbook(CookbookCase):
    def test_list(self):
        self.assertEqual(self.cli("list"), "pancakes  Pancakes\npie  Pie\n")

    def test_list_reports_newer_recipe(self):
        self.write("new", {"version": 9, "title": "New"})
        self.assertEqual(self.cli("list", code=1), "pancakes  Pancakes\npie  Pie\n")

    def test_show(self):
        self.assertEqual(self.cli("show", "pancakes"),
                         "Pancakes\nServes 4\n\n- 2 cups flour\n- 3 eggs\n\n1. Mix.\n2. Fry.\n")
        self.assertEqual(self.cli("show", "pie"),
                         "Pie\nServes 6\n\nCrust:\n- 200 g flour\n\n- salt\n\n1. Bake.\n")

    def test_add_and_rate(self):
        self.cli("add", "Garlic bread", "--serves", "2", "--ingredient", "1 baguette", "--step", "Bake.")
        self.cli("rate", "garlic-bread", "4")
        self.assertIn("Rating ****", self.cli("show", "garlic-bread"))
        self.cli("add", "Garlic bread", code=1)

    def test_rate_keeps_other_keys(self):
        self.cli("rate", "pie", "5")
        self.assertEqual(self.read("pie"), {**PIE, "rating": 5})

    def test_scaling_needs_serves(self):
        self.write("soup", {"title": "Soup", "ingredients": ["1 l water"], "steps": []})
        self.cli("show", "soup", "--serves", "2", code=1)

    def test_shopping(self):
        self.assertEqual(self.cli("shopping", "pancakes", "pie"), "2 cups flour\n3 eggs\n200 g flour\nsalt\n")


if __name__ == "__main__":
    unittest.main()
