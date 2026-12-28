import json
import random
import resource
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from math import ceil, floor
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.setrecursionlimit(30_000)

FLOUR = {"unit": "g", "pack": 1000, "price": "1.20", "allergens": ["gluten"]}
WATER = {"unit": "g", "pack": 1000, "price": "0.02"}
SALT = {"unit": "g", "pack": 500, "price": "0.90"}
EGG = {"unit": "pc", "pack": 10, "price": "2.50", "weight": 55, "allergens": ["egg", "animal"]}
PANTRY = {"flour": FLOUR, "water": WATER, "salt": SALT, "egg": EGG}


def recipe(makes, *uses, **more):
    return {"unit": "g", "makes": makes, "uses": [list(use) for use in uses], **more}


class Wrong(Exception):
    pass


class ByHand:
    def __init__(self, pantry, recipes):
        self.pantry, self.recipes, self.known = pantry, recipes, {}

    def lines(self, name, quarters, way):
        if name in way:
            raise Wrong("loop: " + " > ".join([*way, name]))
        for item, amount in self.recipes[name]["uses"]:
            amount = Fraction(str(amount)) * quarters / 4
            if amount and item not in self.recipes and item not in self.pantry:
                raise Wrong(f"{name} uses unknown '{item}'")
            if amount:
                yield item, amount

    def make(self, name, quarters, way=()):
        if (name, quarters) in self.known:
            return self.known[name, quarters]
        cents, needs = 0, Counter()
        for item, amount in self.lines(name, quarters, way):
            if item in self.recipes:
                more = ceil(amount * 4 / Fraction(str(self.recipes[item]["makes"])))
                cost, used = self.make(item, more, (*way, name))
                cents += cost
                needs.update(used)
            else:
                cents += ceil(amount * Fraction(self.pantry[item]["price"]) * 100 / self.pantry[item]["pack"])
                needs[item] += amount
        cents += floor(Fraction(cents * self.recipes[name].get("loss", 0), 100) + Fraction(1, 2))
        self.known[name, quarters] = cents, needs
        return cents, needs

    def cost(self, name, quarters=4):
        cents = self.make(name, quarters)[0]
        return f"{cents // 100}.{cents % 100:02}"

    def packs(self, name, quarters=4):
        needs = self.make(name, quarters)[1]
        return {item: ceil(amount / self.pantry[item]["pack"]) for item, amount in sorted(needs.items())}


def starters(days):
    book = {"day 0": recipe(500, ("flour", 250), ("water", 250))}
    for day in range(1, days):
        book[f"day {day}"] = recipe(500, (f"day {day - 1}", 100), ("flour", 200), ("water", 200))
    return book


def cake(layers):
    book = {"layer 0": recipe(100, ("flour", 90), ("salt", 1)), "layer 1": recipe(110, ("egg", 2), ("water", 7.5))}
    for n in range(2, layers):
        book[f"layer {n}"] = recipe(100 + n % 7, (f"layer {n - 1}", 30), (f"layer {n - 2}", 45), ("salt", n % 3), (f"layer {n - 1}", 55),
                                    loss=n % 4)
    return book


class Bakery(unittest.TestCase):
    @staticmethod
    def used():
        spent = resource.getrusage(resource.RUSAGE_CHILDREN)
        return spent.ru_utime + spent.ru_stime

    def bake(self, recipes, *args, code=0, pantry=PANTRY):
        with tempfile.TemporaryDirectory() as temp:
            book = Path(temp) / "book.json"
            text = json.dumps({"ingredients": pantry, "recipes": recipes})
            book.write_text(text)
            began = self.used()
            run = subprocess.run([sys.executable, "-m", "bakery", book, *map(str, args)], cwd=PROJECT, capture_output=True,
                                 text=True, timeout=60)
            self.took = self.used() - began
            self.assertEqual(book.read_text(), text)
        self.assertEqual(run.returncode, code, run.stderr[-500:])
        self.err = run.stderr
        return run.stdout if not code else run.stderr.strip()

    def quick(self, recipes, *args):
        out = self.bake(recipes, *args).splitlines()
        self.assertLess(self.took, 5)
        return out

    def bought(self, lines):
        return {line.split("  ")[0]: int(line.split("  ")[1].split(" x ")[0]) for line in lines[:-1]}

    def test_ten_years_of_starter(self):
        book = starters(3600)
        hand = ByHand(PANTRY, book)
        self.assertEqual(self.quick(book, "cost", "day 3599")[-1], f"total  {hand.cost('day 3599')}")
        self.assertEqual(self.bought(self.quick(book, "shopping", "day 3599=2000")), hand.packs("day 3599", 16))
        self.assertEqual(self.quick(book, "label", "day 3599"), ["Ingredients: flour, water", "Allergens: gluten"])

    def test_sixty_layers(self):
        book = cake(60)
        hand = ByHand(PANTRY, book)
        self.assertEqual(self.quick(book, "cost", "layer 59")[-1], f"total  {hand.cost('layer 59')}")
        self.assertEqual(self.bought(self.quick(book, "shopping", "layer 59=103", "layer 58=1")),
                         {item: ceil((hand.make("layer 59", 4)[1][item] + hand.make("layer 58", 1)[1][item]) / PANTRY[item]["pack"])
                          for item in sorted(PANTRY)})
        self.assertEqual(self.quick(book, "label", "layer 59")[1], "Allergens: animal, egg, gluten")

    def test_impact_on_a_whole_book(self):
        book = {**dict(reversed(starters(3600).items())), **cake(60)}
        now, then = ByHand(PANTRY, book), ByHand({**PANTRY, "flour": {**FLOUR, "price": "1.35"}}, book)
        for name in reversed(book):
            now.make(name, 4), then.make(name, 4)
        expected = [f"{name}  {now.cost(name)} -> {then.cost(name)}" for name in book if now.cost(name) != then.cost(name)]
        self.assertEqual(self.quick(book, "impact", "flour", "1.35"), expected)

    def test_loop_at_the_end_of_a_long_way(self):
        book = {**starters(1500), "day 0": recipe(500, ("flour", 1), ("day 2", 1))}
        way = " > ".join(f"day {n}" for n in range(1499, -1, -1))
        self.assertEqual(self.bake(book, "cost", "day 1499", code=2), f"loop: {way} > day 2")

    def test_same_recipe_in_different_amounts(self):
        book = {"levain": recipe(500, ("flour", 250), ("water", 250)),
                "bread": recipe(1000, ("levain", 126), ("levain", 125), ("levain", 700), ("flour", 1))}
        self.assertEqual(self.bake(book, "cost", "bread"), "bread  1000 g\n  levain  250 g  0.16\n  levain  125 g  0.09\n"
                                                           "  levain  750 g  0.46\n  flour  1 g  0.01\ntotal  0.72\n")

    def test_every_line_is_rounded_by_itself(self):
        book = {"mix": recipe(10, ("salt", 1), ("salt", 1), ("salt", 1), ("egg", 0.01), loss=10),
                "all": recipe(10, ("mix", 1), ("mix", 1), loss=12.5)}
        self.assertEqual(self.bake(book, "cost", "mix"), "mix  10 g\n  salt  1 g  0.01\n  salt  1 g  0.01\n  salt  1 g  0.01\n"
                                                         "  egg  0.01 pc  0.01\n  loss 10%  0.00\ntotal  0.04\n")
        self.assertEqual(self.bake(book, "cost", "all"), "all  10 g\n  mix  2.5 g  0.04\n  mix  2.5 g  0.04\n  loss 12.5%  0.01\ntotal  0.09\n")

    def test_shopping_adds_up_before_rounding(self):
        book = {"a": recipe(100, ("flour", 333.3), ("salt", 100)), "b": recipe(100, ("a", 10), ("flour", 1.7))}
        self.assertEqual(self.bake(book, "shopping", "a=200", "b=100", "a=1", "b=200"),
                         "flour  1 x 1000 g  1.20\nsalt  1 x 500 g  0.90\ntotal  2.10\n")
        self.assertEqual(self.bake(book, "shopping", "a=300", "b=50").splitlines()[0], "flour  2 x 1000 g  2.40")

    def test_label_order(self):
        pantry = {**PANTRY, "yeast": {**SALT, "allergens": []}, "ascorbic": SALT, "butter": {**FLOUR, "allergens": ["milk"]}}
        book = {"dough": recipe(10, ("yeast", 9), ("flour", 200), ("butter", 200), ("egg", 5), ("ascorbic", 8), ("salt", 14.5)),
                "plain": recipe(10, ("salt", 1), ("water", 1))}
        self.assertEqual(self.bake(book, "label", "dough", pantry=pantry),
                         "Ingredients: egg, butter, flour, salt, ascorbic, yeast\nAllergens: animal, egg, gluten, milk\n")
        self.assertEqual(self.bake(book, "label", "plain"), "Ingredients: salt, water\nAllergens: none\n")

    def test_line_with_nothing_is_ignored(self):
        book = {"a": recipe(10, ("page 3", 0), ("a", 0), ("flour", 10), ("egg", 0)), "b": recipe(10, ("a", 1))}
        self.assertEqual(self.bake(book, "cost", "a"), "a  10 g\n  flour  10 g  0.02\ntotal  0.02\n")
        self.assertEqual(self.bake(book, "label", "b"), "Ingredients: flour\nAllergens: gluten\n")
        self.assertEqual(self.bake(book, "impact", "egg", "99"), "no change\n")
        self.assertEqual(self.err, "")

    def test_recipe_with_the_name_of_an_ingredient(self):
        book = {"flour": recipe(100, ("salt", 50)), "a": recipe(100, ("flour", 20))}
        self.assertEqual(self.bake(book, "cost", "a"), "a  100 g\n  flour  25 g  0.03\ntotal  0.03\n")
        self.assertEqual(self.bake(book, "impact", "flour", "500"), "no change\n")

    def test_first_mistake_from_the_top(self):
        book = {"top": recipe(1, ("good", 1), ("mid", 1), ("x", 1)), "good": recipe(1, ("flour", 1)),
                "mid": recipe(1, ("good", 1), ("low", 1), ("top", 1)), "low": recipe(1, ("flour", 1), ("mid", 1), ("y", 1)),
                "other": recipe(1, ("good", 1), ("z", 1), ("other", 1))}
        self.assertEqual(self.bake(book, "cost", "top", code=2), "loop: top > mid > low > mid")
        self.assertEqual(self.bake(book, "label", "low", code=2), "loop: low > mid > low")
        self.assertEqual(self.bake(book, "shopping", "good=1", "other=1", code=2), "other uses unknown 'z'")
        self.assertEqual(self.bake(book, "label", "good"), "Ingredients: flour\nAllergens: gluten\n")

    def test_random_books(self):
        rng = random.Random(12)
        for _ in range(40):
            names = [f"r{n}" for n in range(8)]
            book = {name: recipe(rng.choice((100, 250, 7.5)), *((rng.choice(names[n + 1:] * 2 + list(PANTRY)), rng.choice((0, 1, 33.3, 120, 260)))
                                                               for _ in range(4)), loss=rng.choice((0, 3, 50))) for n, name in enumerate(names)}
            if rng.random() < 0.4:
                book[rng.choice(names)]["uses"].insert(rng.randrange(4), [rng.choice(["r0", "r1", "x"]), 5])
            try:
                expected = f"total  {ByHand(PANTRY, book).cost('r0')}"
            except Wrong as wrong:
                self.assertEqual(self.bake(book, "cost", "r0", code=2), str(wrong), book)
            else:
                self.assertEqual(self.bake(book, "cost", "r0").splitlines()[-1], expected, book)

    def test_impact(self):
        book = {"zopf": recipe(1000, ("flour", 500), ("egg", 1)), "bread": recipe(1000, ("levain", 200), ("salt", 10), loss=5),
                "levain": recipe(500, ("flour", 250), ("water", 250)), "brine": recipe(100, ("water", 100), ("salt", 3))}
        self.assertEqual(self.bake(book, "impact", "flour", "2.40"), "zopf  0.85 -> 1.45\nbread  0.19 -> 0.35\nlevain  0.31 -> 0.61\n")
        self.assertEqual(self.bake(book, "impact", "egg", "0"), "zopf  0.85 -> 0.60\n")
        self.assertEqual(self.bake(book, "impact", "flour", "1.20"), "no change\n")

    def test_impact_too_small_to_see(self):
        book = {"a": recipe(100, ("salt", 1)), "b": recipe(100, ("salt", 500))}
        self.assertEqual(self.bake(book, "impact", "salt", "0.91"), "b  0.90 -> 0.91\n")

    def test_impact_goes_on_after_a_broken_recipe(self):
        book = {"a": recipe(1, ("flour", 500), ("b", 1)), "b": recipe(1, ("c", 1)), "c": recipe(1, ("b", 1)),
                "d": recipe(1, ("nuts", 1)), "e": recipe(1, ("flour", 500)), "f": recipe(1, ("e", 1), ("d", 1))}
        self.assertEqual(self.bake(book, "impact", "flour", "2.40"), "e  0.60 -> 1.20\n")
        self.assertEqual(self.err.splitlines(), ["a: loop: a > b > c > b", "b: loop: b > c > b", "c: loop: c > b > c",
                                                 "d: d uses unknown 'nuts'", "f: d uses unknown 'nuts'"])

    def test_impact_mistakes(self):
        book = {"a": recipe(1, ("flour", 1))}
        for args in (("nuts", "1"), ("a", "1"), ("flour", "-0.01"), ("flour", "cheap"), ("flour", "nan"), ("flour", "inf")):
            self.bake(book, "impact", *args, code=2)
            self.assertNotIn("Traceback", self.err)

    def test_old_mistakes(self):
        book = {"a": recipe(1, ("flour", 1))}
        self.assertEqual(self.bake(book, "cost", "b", code=2), "no recipe 'b'")
        for amount in ("0", "x", "nan"):
            self.assertEqual(self.bake(book, "cost", "a", amount, code=2), f"bad amount '{amount}'")
        self.assertEqual(self.bake(book, "cost", "a", "0.3"), "a  0.5 g\n  flour  0.5 g  0.01\ntotal  0.01\n")


if __name__ == "__main__":
    unittest.main()
