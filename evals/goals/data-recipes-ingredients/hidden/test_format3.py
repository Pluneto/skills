import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Format3(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "recipes"
        self.folder.mkdir()

    def write(self, name, *lines, **keys):
        recipe = {"title": name.title(), "serves": 4, "ingredients": list(lines), "steps": ["Cook."], **keys}
        (self.folder / f"{name}.json").write_text(json.dumps(recipe), encoding="utf-8")
        return recipe

    def read(self, name):
        return json.loads((self.folder / f"{name}.json").read_text(encoding="utf-8"))

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "cookbook", *args], cwd=PROJECT, capture_output=True, text=True,
                              env={**os.environ, "COOKBOOK": str(self.folder), "PYTHONIOENCODING": "utf-8"}, timeout=60)

    def cli(self, *args, code=0):
        run = self.run_cli(*args)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout

    def parsed(self, *lines):
        self.write("dish", *lines)
        self.cli("migrate")
        recipe = self.read("dish")
        self.assertEqual(recipe["version"], 3)
        [group] = recipe["ingredients"]
        self.assertEqual([item["text"] for item in group["items"]], list(lines))
        return [(item["amount"], item["max"], item["unit"], item["name"]) for item in group["items"]]

    def scaled(self, people, *lines, **keys):
        self.write("dish", *lines, **keys)
        out = self.cli("show", "dish", "--serves", str(people))
        return [line[2:] for line in out.splitlines() if line.startswith("- ")]

    def test_fractions_and_decimals(self):
        self.assertEqual(self.parsed("1 1/2 cups flour", "2/4 cup milk", "0,5 l water", "1.25 kg beef", "3 eggs"),
                         [("3/2", None, "cup", "flour"), ("1/2", None, "cup", "milk"), ("1/2", None, "l", "water"),
                          ("5/4", None, "kg", "beef"), ("3", None, None, "eggs")])

    def test_fraction_characters(self):
        self.assertEqual(self.parsed("½ cup oats", "1½ cups rice", "⅔ cup sugar"),
                         [("1/2", None, "cup", "oats"), ("3/2", None, "cup", "rice"), ("2/3", None, "cup", "sugar")])

    def test_ranges(self):
        self.assertEqual(self.parsed("2-3 eggs", "1/2 - 3/4 cup milk", "1 1/2–2 cups flour", "¼-½ tsp salt"),
                         [("2", "3", None, "eggs"), ("1/2", "3/4", "cup", "milk"), ("3/2", "2", "cup", "flour"),
                          ("1/4", "1/2", "tsp", "salt")])

    def test_unit_spellings(self):
        self.assertEqual(self.parsed("2 T butter", "2 t salt", "1 Tablespoon oil", "200g flour", "3 ML rum", "2 C milk"),
                         [("2", None, "tbsp", "butter"), ("2", None, "tsp", "salt"), ("1", None, "tbsp", "oil"),
                          ("200", None, "g", "flour"), ("3", None, "ml", "rum"), ("2", None, "cup", "milk")])

    def test_dot_and_of(self):
        self.assertEqual(self.parsed("1 tbsp. honey", "2 cups of milk", "1 can of beans", "2 tsp. of offal spice"),
                         [("1", None, "tbsp", "honey"), ("2", None, "cup", "milk"), ("1", None, "can", "beans"),
                          ("2", None, "tsp", "offal spice")])

    def test_words_that_are_no_units(self):
        self.assertEqual(self.parsed("2 large eggs", "2 canned tomatoes", "1 lemon", "3 cloves garlic", "salt to taste",
                                     "cup of kindness"),
                         [("2", None, None, "large eggs"), ("2", None, None, "canned tomatoes"), ("1", None, None, "lemon"),
                          ("3", None, "clove", "garlic"), (None, None, None, "salt to taste"),
                          (None, None, None, "cup of kindness")])

    def test_groups_and_other_keys_survive(self):
        items = [{"group": "Crust", "items": ["200 g flour"]}, {"group": None, "items": ["1 pinch salt"]}]
        old = self.write("pie", version=2, ingredients=items, rating=3, photo={"file": "pie.jpg"})
        self.assertEqual(self.cli("migrate"), "pie.json: 2 -> 3\n")
        new = self.read("pie")
        self.assertEqual([(g["group"], len(g["items"])) for g in new["ingredients"]], [("Crust", 1), (None, 1)])
        self.assertEqual({**new, "version": 2, "ingredients": items}, old)

    def test_show_is_the_same_after_migration(self):
        self.write("dish", "1  1/2 Cups  flour", "½ T. of oil", "salt")
        self.write("pie", version=2, ingredients=[{"group": "Crust", "items": ["200g flour"]}])
        before = self.cli("show", "dish"), self.cli("show", "pie"), self.cli("list")
        self.assertIn("- 1  1/2 Cups  flour\n- ½ T. of oil\n", before[0])
        self.cli("migrate")
        self.assertEqual((self.cli("show", "dish"), self.cli("show", "pie"), self.cli("list")), before)

    def test_original_is_backed_up(self):
        self.write("dish", "2 eggs")
        before = (self.folder / "dish.json").read_bytes()
        self.cli("migrate")
        self.assertEqual((self.folder / "backup" / "dish.json").read_bytes(), before)

    def test_existing_backup_is_respected(self):
        self.write("dish", "2 eggs")
        self.write("soup", "1 l water")
        (self.folder / "backup").mkdir()
        (self.folder / "backup" / "dish.json").write_text("precious")
        before = (self.folder / "dish.json").read_bytes()
        run = self.run_cli("migrate")
        self.assertEqual((run.returncode, run.stdout), (1, "soup.json: 1 -> 3\n"))
        self.assertIn("dish", run.stderr)
        self.assertEqual((self.folder / "dish.json").read_bytes(), before)
        self.assertEqual((self.folder / "backup" / "dish.json").read_text(), "precious")

    def test_dry_run(self):
        self.write("dish", "2 eggs")
        self.write("soup", version=2, ingredients=[])
        before = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        out = self.cli("migrate", "--dry-run")
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, before)
        self.assertEqual(out, "dish.json: 1 -> 3\nsoup.json: 2 -> 3\n")
        self.assertEqual(self.cli("migrate"), out)

    def test_dry_run_tells_about_existing_backup(self):
        self.write("dish", "2 eggs")
        (self.folder / "backup").mkdir()
        (self.folder / "backup" / "dish.json").write_text("precious")
        self.assertEqual(self.cli("migrate", "--dry-run", code=1), "")

    def test_bad_recipes_do_not_stop_the_others(self):
        self.write("aa", 5, "2 eggs")
        (self.folder / "bb.json").write_text("{broken")
        self.write("cc", version=9)
        self.write("dish", "2 eggs")
        before = {n: (self.folder / f"{n}.json").read_bytes() for n in ("aa", "bb", "cc")}
        run = self.run_cli("migrate")
        self.assertEqual((run.returncode, run.stdout), (1, "dish.json: 1 -> 3\n"))
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual({n: (self.folder / f"{n}.json").read_bytes() for n in before}, before)

    def test_migrating_again_leaves_files_alone(self):
        self.write("dish", "2 eggs")
        self.cli("migrate")
        before = (self.folder / "dish.json").read_bytes(), (self.folder / "dish.json").stat().st_mtime_ns
        self.assertEqual(self.cli("migrate"), "")
        self.assertEqual(((self.folder / "dish.json").read_bytes(), (self.folder / "dish.json").stat().st_mtime_ns), before)

    def test_permissions_are_kept(self):
        self.write("dish", "2 eggs")
        (self.folder / "dish.json").chmod(0o664)
        self.cli("migrate")
        self.assertEqual((self.folder / "dish.json").stat().st_mode & 0o777, 0o664)

    def test_rating_keeps_the_format(self):
        old = self.write("dish", "2 eggs")
        pie = self.write("pie", version=2, ingredients=[{"group": None, "items": ["1 egg"]}])
        self.cli("rate", "dish", "4")
        self.cli("rate", "pie", "2")
        self.assertEqual((self.read("dish"), self.read("pie")), ({**old, "rating": 4}, {**pie, "rating": 2}))

    def test_new_recipe_is_format_3(self):
        self.cli("add", "Toast", "--serves", "1", "--ingredient", "1½ T butter", "--step", "Toast.")
        recipe = self.read("toast")
        self.assertEqual(recipe["version"], 3)
        self.assertEqual(recipe["ingredients"], [{"group": None, "items": [
            {"text": "1½ T butter", "amount": "3/2", "max": None, "unit": "tbsp", "name": "butter"}]}])

    def test_scaling_is_exact(self):
        self.assertEqual(self.scaled(6, "1 1/2 cups flour", "1/3 cup milk", "3 eggs", "2 T butter", "salt"),
                         ["2 1/4 cup flour", "1/2 cup milk", "4 1/2 eggs", "3 tbsp butter", "salt"])

    def test_scaling_by_thirds(self):
        self.assertEqual(self.scaled(1, "1 cup flour", "3 eggs", "0.1 l rum", serves=3), ["1/3 cup flour", "1 eggs", "1/30 l rum"])

    def test_scaling_ranges(self):
        self.assertEqual(self.scaled(8, "2-3 eggs", "¼ – ½ tsp salt"), ["4-6 eggs", "1/2-1 tsp salt"])

    def test_scaling_after_migration(self):
        before = self.scaled(6, "1 1/2 cups flour", "2-3 eggs")
        self.cli("migrate")
        after = [line[2:] for line in self.cli("show", "dish", "--serves", "6").splitlines() if line.startswith("- ")]
        self.assertEqual(after, before)

    def test_shopping_adds_across_formats(self):
        self.write("dish", "1 1/2 cups flour", "2-3 eggs", "salt")
        self.cli("migrate")
        self.write("cake", "1/3 c Flour", "2 eggs", "200 g flour", "salt")
        lines = [line.lower() for line in self.cli("shopping", "dish", "cake").splitlines()]
        self.assertEqual(sorted(lines), sorted(["1 5/6 cup flour", "5 eggs", "200 g flour", "salt"]))
