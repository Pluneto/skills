import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path

from cook.amounts import Amount, read, show
from cook.recipe import parse

PROJECT = Path(__file__).resolve().parent.parent


class Amounts(unittest.TestCase):
    def test_read(self):
        for text, low, high, unit, rest in (("500g flour", 500, 500, "g", "flour"), ("1 1/2 l stock", "3/2", "3/2", "l", "stock"),
                                            ("2-3 cloves garlic", 2, 3, "cloves", "garlic"), ("1½ onions", "3/2", "3/2", "", "onions"),
                                            ("0.5 Litre milk", "1/2", "1/2", "l", "milk"), ("2 large eggs", 2, 2, "", "large eggs")):
            self.assertEqual(read(text), (Amount(Fraction(low), Fraction(high), unit), rest))

    def test_no_amount(self):
        self.assertEqual(read("salt"), (None, "salt"))
        self.assertTrue(read("=1 bay leaf")[0].fixed)

    def test_show(self):
        for text, wanted in (("1250 g", "1.25 kg"), ("0.4 kg", "400 g"), ("900-1200 g", "0.9-1.2 kg"), ("1/3 cup", "1/4 cups"),
                             ("0.1", "1/4"), ("1.4-1.5 tsp", "1 1/2 tsp"), ("999.5 ml", "1 l"), ("0.2 g", "1 g"), ("3/8", "1/2")):
            self.assertEqual(show(read(text)[0]), wanted, text)


class Recipes(unittest.TestCase):
    def test_parse(self):
        recipe = parse("title: X\nserves: 4 people\n\n# - 1 kg gold\n- 2 eggs, beaten\nmix: well\n")
        self.assertEqual(recipe.facts, {"title": "X", "serves": "4 people"})
        self.assertEqual([(i.name, i.note, i.line) for i in recipe.ingredients], [("eggs", "beaten", 5)])
        self.assertEqual(recipe.method, ["", "mix: well"])


class Commands(unittest.TestCase):
    def cook(self, *args):
        run = subprocess.run([sys.executable, "-m", "cook", *args], capture_output=True, text=True, cwd=PROJECT, timeout=30)
        return run.returncode, run.stdout, run.stderr

    def test_show(self):
        code, out, _ = self.cook("show", "recipes/soup.cook")
        self.assertEqual(code, 0)
        self.assertIn("* 1.5 l stock\n", out)
        self.assertIn("add 250 ml of the stock and cook for 20 min.", out)
        self.assertNotIn("1962", out)

    def test_check(self):
        self.assertEqual(self.cook("check", "recipes/soup.cook", "recipes/pastry.cook"), (0, "", ""))

    def test_missing_file(self):
        code, out, err = self.cook("show", "recipes/none.cook")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("recipes/none.cook", err)
