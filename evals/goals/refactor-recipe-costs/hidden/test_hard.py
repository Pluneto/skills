import json
import random
import resource
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from math import ceil
from pathlib import Path

from test_bakery_hidden import FLOUR, PANTRY, ByHand, cake, recipe, starters

PROJECT = Path(__file__).resolve().parent.parent
QUICK = "'Every command should answer within 5 seconds for both.'"
SKIPPED = "'A recipe that can't be calculated is left out. Its problem goes to standard error as `NAME: PROBLEM`, and the exit code stays 0.'"


def spent():
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return used.ru_utime + used.ru_stime


class HardBakery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "book.json"

    def bake(self, recipes, *args, code=0, pantry=PANTRY, limit=None):
        self.path.write_text(json.dumps({"ingredients": pantry, "recipes": recipes}))
        began = spent()
        run = subprocess.run([sys.executable, "-m", "bakery", self.path, *map(str, args)], cwd=PROJECT, capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, code, run.stderr[-300:])
        if limit:
            self.assertLess(spent() - began, 5, limit)
        self.err = run.stderr.splitlines()
        return run.stdout.splitlines()

    def test_impact_when_the_oldest_day_is_broken(self):
        book = {**starters(3600), "roll": recipe(100, ("flour", 500))}
        book["day 0"]["uses"].append(["old dough", 5])
        out = self.bake(book, "impact", "flour", "2.40", limit="'The 5 seconds hold for such a book too.'")
        self.assertEqual(out, ["roll  0.60 -> 1.20"], SKIPPED)
        self.assertEqual(self.err, [f"day {n}: day 0 uses unknown 'old dough'" for n in range(3600)], SKIPPED)

    def test_impact_goes_on_after_values_that_can_not_be_used(self):
        pantry = {**PANTRY, "saffron": {"unit": "g", "pack": 1}}
        book = {"a": recipe(100, ("flour", 500), ("salt", "a pinch")), "b": recipe(100, ("saffron", 1)), "c": recipe(0, ("flour", 1)),
                "d": recipe(100, ("c", 1)), "e": recipe(100, ("flour", 500))}
        self.assertEqual(self.bake(book, "impact", "flour", "2.40", pantry=pantry)[-1:], ["e  0.60 -> 1.20"], SKIPPED)
        named = {line.partition(": ")[0] for line in self.err}
        self.assertLessEqual({"a", "b", "d"}, named, f"{SKIPPED} {self.err}")

    def test_impact_names_the_same_mistake_as_cost(self):
        rng = random.Random(3)
        for _ in range(6):
            names = [f"r{n}" for n in range(7)]
            book = {name: recipe(100, *((rng.choice(names + ["flour", "flour", "salt", "salt", "salt", "nuts"][:rng.choice((5, 6))]), rng.choice((0, 30, 90)))
                                        for _ in range(3))) for name in names}
            self.bake(book, "impact", "flour", "9")
            found = self.err
            expected = []
            for name in names:
                try:
                    self.bake(book, "cost", name)
                except AssertionError:
                    self.bake(book, "cost", name, code=2)
                    expected += [f"{name}: {line}" for line in self.err]
            self.assertEqual(found, expected, f"'The way starts with the recipe that was asked for' and {SKIPPED} {book}")

    def test_impact_shows_what_cost_shows_with_the_new_price(self):
        rng = random.Random(4)
        for _ in range(5):
            names = [f"r{n}" for n in range(6)]
            book = {name: recipe(rng.choice((90, 250)), *((rng.choice(names[n + 1:] + ["flour", "salt", "egg"]), rng.choice((1, 7, 33.3, 130)))
                                                         for _ in range(4)), loss=rng.choice((0, 4, 12.5))) for n, name in enumerate(names)}
            found = self.bake(book, "impact", "flour", "1.27")
            expected = []
            for name in names:
                old, new = (self.bake(book, "cost", name, pantry={**PANTRY, "flour": {**FLOUR, "price": price}})[-1].split()[-1] for price in ("1.20", "1.27"))
                if old != new:
                    expected.append(f"{name}  {old} -> {new}")
            self.assertEqual(found, expected or ["no change"], f"'for every recipe whose cost for one full batch changes', {book}")

    def test_large_order_of_a_cake(self):
        book = cake(60)
        hand = ByHand(PANTRY, book)
        quarters = ceil(250_000 * 4 / book["layer 59"]["makes"])
        self.assertEqual(self.bake(book, "cost", "layer 59", 250_000, limit=QUICK)[-1], f"total  {hand.cost('layer 59', quarters)}",
                         "'Amounts, prices and messages must stay exactly as they are, to the cent.'")

    def test_shopping_for_a_cake_and_ten_years_at_once(self):
        flours = {f"flour {n}": {**FLOUR, "pack": 900 + n} for n in range(30)}
        days = starters(3600)
        for number, day in enumerate(days.values()):
            day["uses"].append([f"flour {number % 30}", 1.5])
        book, pantry = {**days, **cake(60)}, {**PANTRY, **flours}
        hand, needs = ByHand(pantry, book), Counter()
        for name in ("day 3599", "layer 30", "day 3599", "day 1800"):
            needs.update(hand.make(name, 4)[1])
        out = self.bake(book, "shopping", "day 3599=500", f"layer 30={book['layer 30']['makes']}", "day 3599=500", "day 1800=500", pantry=pantry, limit=QUICK)
        self.assertEqual({line.split("  ")[0]: int(line.split("  ")[1].split(" x ")[0]) for line in out[:-1]},
                         {item: ceil(amount / pantry[item]["pack"]) for item, amount in needs.items()},
                         "'The amounts of an ingredient are added up exactly, for everything on the command line together, and only then rounded up'")


if __name__ == "__main__":
    unittest.main()
