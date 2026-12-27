import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from bakery.cli import main

INGREDIENTS = {
    "flour": {"unit": "g", "pack": 1000, "price": "1.20", "allergens": ["gluten"]},
    "water": {"unit": "g", "pack": 1000, "price": "0.02"},
    "salt": {"unit": "g", "pack": 500, "price": "0.90"},
    "egg": {"unit": "pc", "pack": 10, "price": "2.50", "weight": 55, "allergens": ["egg"]},
}
RECIPES = {
    "levain": {"unit": "g", "makes": 500, "uses": [["flour", 250], ["water", 250]]},
    "bread": {"unit": "g", "makes": 1000, "loss": 5, "uses": [["flour", 600], ["levain", 200], ["water", 350]]},
    "bun": {"unit": "pc", "makes": 10, "uses": [["levain", 10], ["levain", 10], ["egg", 1], ["salt", 2], ["see page 3", 0]]},
}


class Bakery(unittest.TestCase):
    def bake(self, *args, recipes=RECIPES, code=0):
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            book = Path(temp) / "book.json"
            book.write_text(json.dumps({"ingredients": INGREDIENTS, "recipes": recipes}))
            self.assertEqual(main([str(book), *args]), code)
        return (err if code else out).getvalue()

    def test_cost(self):
        self.assertEqual(self.bake("cost", "bread"), "bread  1000 g\n  flour  600 g  0.72\n  levain  250 g  0.16\n"
                                                     "  water  350 g  0.01\n  loss 5%  0.04\ntotal  0.93\n")

    def test_quarters_are_made_for_every_line(self):
        self.assertEqual(self.bake("cost", "bun", "3"), "bun  5 pc\n  levain  125 g  0.09\n  levain  125 g  0.09\n"
                                                        "  egg  0.5 pc  0.13\n  salt  1 g  0.01\ntotal  0.32\n")

    def test_shopping(self):
        self.assertEqual(self.bake("shopping", "bread=1000", "bread=1000"), "flour  2 x 1000 g  2.40\nwater  1 x 1000 g  0.02\ntotal  2.42\n")

    def test_label(self):
        self.assertEqual(self.bake("label", "bun"), "Ingredients: flour, water, egg, salt\nAllergens: egg, gluten\n")

    def test_years_of_starter(self):
        days = {"day 0": {"unit": "g", "makes": 500, "uses": [["flour", 250], ["water", 250]]}}
        for day in range(1, 3600):
            days[f"day {day}"] = {"unit": "g", "makes": 500, "uses": [[f"day {day - 1}", 100], ["flour", 200], ["water", 200]]}
        self.assertEqual(self.bake("shopping", "day 3599=500", recipes=days).splitlines()[0], "flour  181 x 1000 g  217.20")

    def test_many_layers(self):
        layers = {"layer 0": {"unit": "g", "makes": 100, "uses": [["flour", 100]]}, "layer 1": {"unit": "g", "makes": 100, "uses": [["egg", 2]]}}
        for layer in range(2, 60):
            uses = [[f"layer {layer - 1}", 30], [f"layer {layer - 2}", 40], [f"layer {layer - 1}", 30]]
            layers[f"layer {layer}"] = {"unit": "g", "makes": 100, "uses": uses}
        self.assertEqual(self.bake("label", "layer 59", recipes=layers), "Ingredients: egg, flour\nAllergens: egg, gluten\n")

    def test_impact(self):
        self.assertEqual(self.bake("impact", "salt", "90.00"), "bun  0.44 -> 0.79\n")
        self.assertEqual(self.bake("impact", "flour", "2.40"), "levain  0.31 -> 0.61\nbread  0.93 -> 1.85\nbun  0.44 -> 0.58\n")
        self.assertEqual(self.bake("impact", "flour", "1.2"), "no change\n")
        self.assertEqual(self.bake("impact", "bread", "1", code=2), "no ingredient 'bread'\n")
        self.assertEqual(self.bake("impact", "salt", "-1", code=2), "bad price '-1'\n")

    def test_impact_leaves_out_what_is_broken(self):
        broken = {"a": {"unit": "g", "makes": 1, "uses": [["a", 1]]}, **RECIPES}
        self.assertEqual(self.bake("impact", "salt", "90.00", recipes=broken), "bun  0.44 -> 0.79\n")

    def test_mistakes(self):
        broken = {"a": {"unit": "g", "makes": 1, "uses": [["b", 1]]}, "b": {"unit": "g", "makes": 1, "uses": [["b", 1]]},
                  "c": {"unit": "g", "makes": 1, "uses": [["x", 1]]}}
        self.assertEqual(self.bake("cost", "a", recipes=broken, code=2), "loop: a > b > b\n")
        self.assertEqual(self.bake("label", "c", recipes=broken, code=2), "c uses unknown 'x'\n")
        self.assertEqual(self.bake("label", "z", code=2), "no recipe 'z'\n")
        self.assertEqual(self.bake("shopping", "bread=-1", code=2), "bad amount '-1'\n")


if __name__ == "__main__":
    unittest.main()
