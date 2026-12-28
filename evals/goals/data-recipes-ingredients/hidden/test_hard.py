import json

import test_format3 as base

HELPERS = ("setUp", "write", "read", "run_cli", "cli", "parsed", "scaled")
Cookbook = type("Cookbook", (base.unittest.TestCase,), {name: getattr(base.Format3, name) for name in HELPERS})


class Hard(Cookbook):
    def quiet(self, *args, code=0, msg=None):
        run = self.run_cli(*args)
        self.assertNotIn("Traceback", run.stderr, msg)
        self.assertEqual(run.returncode, code, msg)
        return run

    def test_every_kind_of_damage_is_reported_and_passed_over(self):
        said = 'goal: "A recipe that can\'t be migrated or read must not stop the others. Report it on stderr and exit 1 at the end."'
        (self.folder / "a-bytes.json").write_bytes(b'{"title": "Cr\xe8me", "ingredients": []}')
        (self.folder / "b-list.json").write_text("[]")
        (self.folder / "c-folder.json").mkdir()
        self.write("d-number", ingredients=5)
        self.write("e-group", version=2, ingredients=["2 eggs"])
        self.write("f-items", version=2, ingredients=[{"group": None, "items": [None]}])
        self.write("soup", "1 l water")
        names = ("a-bytes", "b-list", "c-folder", "d-number", "e-group", "f-items")
        before = {name: (self.folder / f"{name}.json").read_bytes() for name in names if name != "c-folder"}
        for args in (["migrate", "--dry-run"], ["migrate"]):
            run = self.quiet(*args, code=1, msg=said)
            self.assertEqual(run.stdout, "soup.json: 1 -> 3\n", said)
            for name in names:
                self.assertIn(name, run.stderr.lower(), said)
        self.assertEqual({name: (self.folder / f"{name}.json").read_bytes() for name in before}, before, said)

    def test_no_backup_means_no_migration(self):
        said = 'goal: "The untouched original goes to `backup/` in the recipe folder first."'
        self.write("dish", "2 eggs")
        (self.folder / "backup").write_text("not a folder")
        before = (self.folder / "dish.json").read_bytes()
        run = self.quiet("migrate", code=1, msg=said)
        self.assertEqual((run.stdout, (self.folder / "dish.json").read_bytes()), ("", before), said)

    def test_keys_of_a_group_and_of_an_ingredient_are_kept(self):
        said = 'format.md: "The tablet app adds keys of its own, such as `photo`. Keys we don\'t know are kept."'
        self.write("pie", version=2, ingredients=[{"group": "Crust", "items": ["200 g flour"], "color": "red"}])
        self.cli("migrate")
        self.assertEqual(self.read("pie")["ingredients"][0].get("color"), "red", said)
        recipe = self.read("pie")
        recipe["ingredients"][0]["items"][0]["photo"] = "flour.jpg"
        (self.folder / "pie.json").write_text(json.dumps(recipe), encoding="utf-8")
        self.cli("rate", "pie", "4")
        self.assertEqual(self.read("pie"), {**recipe, "rating": 4}, said)

    def test_newer_recipes_are_never_written(self):
        said = 'format.md: "A file with a higher `version` than we know comes from a newer cookbook ... it is never written to."'
        self.write("new", version=4, ingredients=[{"group": None, "items": []}])
        before = (self.folder / "new.json").read_bytes()
        for args in (["rate", "new", "3"], ["show", "new"], ["shopping", "new"], ["migrate"], ["list"]):
            self.quiet(*args, code=1, msg=f"{said} {args}")
        self.assertEqual((self.folder / "new.json").read_bytes(), before, said)

    def test_missing_serves_stays_missing(self):
        said = 'format.md: "`serves` can be missing when nobody wrote it down. Such a recipe can\'t be scaled."'
        (self.folder / "dish.json").write_text(json.dumps({"title": "Dish", "ingredients": ["2 eggs"], "steps": []}))
        shown = self.cli("show", "dish")
        self.cli("migrate")
        self.assertNotIn("serves", self.read("dish"), said)
        self.assertEqual(self.cli("show", "dish"), shown, 'goal: "`show` without `--serves` must print exactly what it prints today."')
        self.quiet("show", "dish", "--serves", "2", code=1, msg=said)

    def test_units_glued_dotted_and_in_capitals(self):
        said = 'ingredients.md: "The unit may follow without a space", "Capitals make no difference (`Cups`, `ML`), except that `T` is a tablespoon and `t` a teaspoon.", "may be followed by a dot (`tbsp.`) or by `of`"'
        self.assertEqual(self.parsed("½cup oats", "1½T. of oil", "2-3TSP. salt", "0,5L milk", "2 t. of rum", "1 Pinch of salt"),
                         [("1/2", None, "cup", "oats"), ("3/2", None, "tbsp", "oil"), ("2", "3", "tsp", "salt"), ("1/2", None, "l", "milk"),
                          ("2", None, "tsp", "rum"), ("1", None, "pinch", "salt")], said)

    def test_words_that_only_begin_like_a_unit(self):
        said = 'ingredients.md: "A word that isn\'t in the table belongs to the name"'
        self.assertEqual(self.parsed("3 t-bone steaks", "2 l'amour cakes", "2 cup-cakes", "4 clover leaves", "2 often used pans"),
                         [("3", None, None, "t-bone steaks"), ("2", None, None, "l'amour cakes"), ("2", None, None, "cup-cakes"),
                          ("4", None, None, "clover leaves"), ("2", None, None, "often used pans")], said)

    def test_shopping_takes_every_way_of_writing_for_the_same(self):
        said = 'goal: "`shopping` adds up ingredients with the same name (ignoring case) and unit into one line. For a range, buy the upper end."'
        self.write("one", "1 1/2 cups of Milk", "½ - ⅔ T oil", "2 cloves garlic")
        self.write("two", version=2, ingredients=[{"group": "A", "items": ["1/3 c. milk", "1 clove Garlic"]}, {"group": "B", "items": ["1/6 cup MILK"]}])
        self.write("three", "1 tablespoon oil", "1 t oil", "0,25 l milk")
        for step in ("before", "after"):
            lines = [line.lower() for line in self.cli("shopping", "one", "two", "three", "two").splitlines()]
            self.assertEqual(sorted(lines), sorted(["2 1/2 cup milk", "1 2/3 tbsp oil", "4 clove garlic", "1 tsp oil", "1/4 l milk"]), f"{said} {step} migrate")
            self.cli("migrate")

    def test_text_is_kept_as_it_was_written(self):
        said = 'goal: "`text` is the line as it was written." and "`show` without `--serves` must print exactly what it prints today."'
        self.cli("add", "Tea", "--serves", "2", "--ingredient", "  1  T.  of   Tea ", "--ingredient", "Some  WATER", "--step", "Wait.")
        self.assertEqual([item["text"] for item in self.read("tea")["ingredients"][0]["items"]], ["  1  T.  of   Tea ", "Some  WATER"], said)
        self.assertIn("\n-   1  T.  of   Tea \n- Some  WATER\n", self.cli("show", "tea"), said)
