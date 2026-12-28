import test_scale_shop as base

STAYS = 'goal: "Everything else stays exactly as it is in the file, comments, spacing and line ends too"'


class Hard(base.Cook):
    def test_spaces_inside_braces_stay(self):
        self.assertEqual(self.lines("- 1 egg", "Add { 250 ml }, {500 g } and { =1 tsp }."),
                         ["- 2 egg", "Add { 500 ml }, {1 kg } and { =1 tsp }."], STAYS)

    def test_numbers_in_names_and_notes_stay(self):
        lines = ["- 500 g flour type 405, 20 g of it for the table", "- eggs, 2 or 3", "- 2 large eggs, 1 for the glaze"]
        self.assertEqual(self.lines(*lines), ["- 1 kg flour type 405, 20 g of it for the table", "- eggs, 2 or 3", "- 4 large eggs, 1 for the glaze"], STAYS)

    def test_part_of_another_recipe_is_not_rounded_before_adding(self):
        said = 'goal: "Add first, then round up" and "as often as they are made, and so on for theirs"'
        self.file("cream.cook", "- 1/4 l milk\n")
        self.file("pastry.cook", "- 300 g flour\n- 4 eggs\n- 1/3 @cream.cook\n")
        path = self.file("a.cook", "serves: 4\n- 1/2 @pastry.cook\n- 0.2 g flour\n")
        self.assertEqual(self.shop(path + ":3"), ["- 2 eggs", "- 113 g flour", "- 32 ml milk"], said)

    def test_fixed_recipe_inside_another_stays_the_same(self):
        said = 'docs/format.md: "What has a `=` in it stays the same then too."'
        self.file("glaze.cook", "- 100 g sugar\n- =1 pinch salt\n")
        self.file("cake.cook", "- 200 g flour\n- =2 @glaze.cook\n")
        path = self.file("a.cook", "serves: 2\n- 3 @cake.cook\n")
        self.assertEqual(self.shop(path + ":8"), ["- 2.4 kg flour", "- 1 pinches salt", "- 200 g sugar"], said)

    def test_circle_is_found_wherever_it_starts_and_however_it_is_written(self):
        said = 'goal: "A recipe that ends up needing itself is a problem in the file."'
        self.file("sub/c.cook", "- 1 egg\n- @../sub/../sub/b.cook\n")
        self.file("sub/b.cook", "- 1/2 @./c.cook\n")
        good = self.file("good.cook", "- 1 leek\n")
        start = self.file("a.cook", "- 3 leeks\n- @sub/b.cook\n")
        for path in (start, str(self.folder / "sub" / "b.cook")):
            run = base.subprocess.run([base.sys.executable, "-m", "cook", "shop", good, path], capture_output=True, text=True, cwd=base.PROJECT, timeout=60)
            self.assertEqual((run.returncode, run.stdout), (1, ""), f"{said} README: \"A command that fails prints nothing on standard output.\"")
            self.assertNotIn("Traceback", run.stderr, said)
            self.assertTrue(run.stderr.strip(), said)

    def test_saved_scaled_recipe_shops_like_the_order_for_that_many(self):
        said = 'goal: "`soup.cook:12` means the soup for 12 people" and "we save it as a new recipe"'
        self.file("pastry.cook", "for: 6\n- 300 g flour\n- =1 pinch salt\n")
        path = self.file("a.cook", "serves: 4 people\n- 500 g leeks\n- 2-3 onions\n- =1 bay leaf\n- @pastry.cook\n- salt\nAdd {250 ml}.\n")
        saved = self.file("b.cook", self.cook("scale", path, "--serves", "12"))
        want = ["- 1 bay leaf", "- 900 g flour", "- 1.5 kg leeks", "- 9 onions", "- 1 pinches salt", "- salt"]
        self.assertEqual(sorted(self.shop(path + ":12")), sorted(want), said)
        self.assertEqual(sorted(self.shop(saved)), sorted(want), said)

    def test_file_from_a_windows_editor_works_in_every_command(self):
        said = 'README: `show` "prints the recipe tidied up for reading"; goal: `soup.cook:12` "means the soup for 12 people"'
        path = self.file("a.cook", "\ufefftitle: Soup\r\nserves: 4\r\n- 500 g leeks, sliced\r\n- salt\r\nAdd {250 ml}.\r\n")
        self.assertEqual(self.shop(path + ":8"), ["- 1 kg leeks", "- salt"], said)
        self.assertEqual(self.cook("show", path).splitlines(), ["Soup", "for 4", "", "* 500 g leeks (sliced)", "* salt", "", "Add 250 ml."], said)
        self.assertEqual(self.cook("check", path), "", said)
        self.assertEqual(self.cook("scale", path, "--serves", "8"),
                         "\ufefftitle: Soup\r\nserves: 8\r\n- 1 kg leeks, sliced\r\n- salt\r\nAdd {500 ml}.\r\n", STAYS)

    def test_recipe_without_a_usable_number_of_people(self):
        said = 'goal: "A recipe that doesn\'t say for how many it is can\'t be scaled; that is a problem in the file."'
        for text in ("serves: 0\n- 1 egg\n", "title: for 4\n- 1 egg\nserves: 4\n", "# serves: 4\n- 1 egg\n"):
            path = self.file("a.cook", text)
            for args in (("scale", path, "--serves", "4"), ("shop", path + ":4")):
                run = base.subprocess.run([base.sys.executable, "-m", "cook", *args], capture_output=True, text=True, cwd=base.PROJECT, timeout=60)
                self.assertEqual((run.returncode, run.stdout), (1, ""), f"{said} {text!r} {args[0]}")
                self.assertNotIn("Traceback", run.stderr, said)
            self.assertIn("egg", self.shop(path)[0], 'goal: "`soup.cook` as it is in the file"')
