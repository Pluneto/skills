import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Cook(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return str(path)

    def cook(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "cook", *map(str, args)], capture_output=True, cwd=PROJECT, timeout=30)
        self.err = run.stderr.decode("utf-8")
        self.assertEqual(run.returncode, code, self.err)
        self.assertNotIn("Traceback", self.err)
        if code:
            self.assertEqual(run.stdout, b"")
            self.assertTrue(self.err.strip())
        return run.stdout.decode("utf-8")

    def scale(self, text, people, code=0):
        return self.cook("scale", self.file("r.cook", text), "--serves", people, code=code)

    def lines(self, *lines, people=8):
        text = self.scale("serves: 4\n\n" + "\n".join(lines) + "\n", people)
        self.assertTrue(text.startswith(f"serves: {people}\n\n"), text)
        return text.split("\n")[2:-1]

    def shop(self, *orders):
        return self.cook("shop", *orders).casefold().splitlines()


class Scale(Cook):
    def test_amounts_are_written_the_documented_way(self):
        self.assertEqual(self.lines("- 500 g leeks, sliced", "- 1 1/2 l stock", "- 0.2 kg butter", "- 1½ onions", "- 1/3 cup oil",
                                    "- 300 gr rice"),
                         ["- 1 kg leeks, sliced", "- 3 l stock", "- 400 g butter", "- 3 onions", "- 3/4 cups oil", "- 600 g rice"])

    def test_scaling_down_never_to_nothing(self):
        self.assertEqual(self.lines("- 1 g saffron", "- 1/2 tsp salt", "- 3 eggs", "- 1 kg flour", people=1),
                         ["- 1 g saffron", "- 1/4 tsp salt", "- 3/4 eggs", "- 250 g flour"])

    def test_ranges(self):
        self.assertEqual(self.lines("- 2-3 cloves garlic", "- 450-600g beans"), ["- 4-6 cloves garlic", "- 0.9-1.2 kg beans"])
        self.assertEqual(self.lines("- 1-1 1/4 tsp salt", people=1), ["- 1/4 tsp salt"])

    def test_spacing_stays(self):
        self.assertEqual(self.lines("-   500g   flour ,  sifted  ", "- 2  large eggs", "", "  - 3 g is no ingredient"),
                         ["-   1 kg   flour ,  sifted  ", "- 4  large eggs", "", "  - 3 g is no ingredient"])

    def test_fixed_missing_and_commented_amounts_stay(self):
        kept = ["- =1 bay leaf", "- = 2 l water", "- salt", "# - 500 g flour", "# {200 ml}", "#serves: 4"]
        self.assertEqual(self.lines(*kept), kept)

    def test_other_recipes(self):
        self.assertEqual(self.lines("- 1/2 @pastry.cook", "- @stock.cook, warm", "- =1 @glaze.cook"),
                         ["- 1 @pastry.cook", "- 2 @stock.cook, warm", "- =1 @glaze.cook"])

    def test_amounts_in_the_method(self):
        self.assertEqual(self.lines("- 1 egg", "", "Add {250 ml} for 20 min at 180, {=1 tsp} of it, {1-2} eggs {see page 4} {4 people}{}."),
                         ["- 2 egg", "", "Add {500 ml} for 20 min at 180, {=1 tsp} of it, {2-4} eggs {see page 4} {4 people}{}."])

    def test_number_of_people_in_every_form(self):
        self.assertEqual(self.scale("title: Soup for 4\nfor:  4 people\n- 1 egg\nserves: 4 in the method\n", 6),
                         "title: Soup for 4\nfor:  6 people\n- 1 1/2 egg\nserves: 4 in the method\n")

    def test_same_number_gives_the_file_itself(self):
        text = "\ufefftitle: X\r\nserves: 4\r\n\r\n- 500 gr flour\r\n- 0.50 kg nuts\r\nMix {1/3 cup}  \r\nend"
        self.assertEqual(self.scale(text, 4), text)

    def test_line_ends_and_last_line(self):
        self.assertEqual(self.scale("serves: 2\r\n- 1 egg\r\n\r\nMix {10 g}", 4), "serves: 4\r\n- 2 egg\r\n\r\nMix {20 g}")

    def test_file_is_not_changed_and_result_scales_back(self):
        text = "serves: 4\n- 250 g flour\n- 2 eggs\n- 1/2 @p.cook\nAdd {100 g}.\n"
        self.assertEqual(self.scale(self.scale(text, 12), 4), text)
        self.scale(text, 8)
        self.assertEqual((self.folder / "r.cook").read_text(), text)

    def test_problems(self):
        self.scale("title: X\n- 1 egg\n", 4, code=1)
        self.scale("serves: some\n- 1 egg\n", 4, code=1)
        for people in ("0", "-2", "x"):
            self.scale("serves: 4\n- 1 egg\n", people, code=2)
        self.cook("scale", self.folder / "none.cook", "--serves", "4", code=1)


class Shop(Cook):
    def test_adds_same_names_and_sorts(self):
        one = self.file("a.cook", "- 700 g leeks, sliced\n- 2 onions\n- 0.5 l milk\n")
        two = self.file("b.cook", "- 0.5 kg Leeks\n- 1 onions, red\n- 250 ml milk\n- 3 Bananas\n")
        self.assertEqual(self.shop(one, two), ["- 3 bananas", "- 1.2 kg leeks", "- 750 ml milk", "- 3 onions"])

    def test_number_of_people(self):
        path = self.file("a.cook", "for: 4\n- 100 g rice\n- =1 bay leaf\n")
        self.assertEqual(self.shop(path + ":12", path), ["- 2 bay leaf", "- 400 g rice"])

    def test_what_does_not_add_up(self):
        path = self.file("a.cook", "- 200 g onions\n- 2 onions\n- onions, for show\n- 1 tbsp oil\n- 1 tsp oil\n- 2 tbsp oil\n- Onions\n")
        found = self.shop(path)
        self.assertEqual(sorted(found), sorted(["- 200 g onions", "- 2 onions", "- onions", "- 3 tbsp oil", "- 1 tsp oil"]))
        self.assertTrue(all("oil" in line for line in found[:2]))

    def test_adds_before_rounding_up(self):
        path = self.file("a.cook", "- 1/3 lemons\n- 1/3 lemons, for the end\n- 1/3 lemons\n- 1 1/4 eggs\n- 1001 g flour\n- 0.4 g saffron\n- 999.5 ml milk\n")
        self.assertEqual(self.shop(path), ["- 2 eggs", "- 1.01 kg flour", "- 1 lemons", "- 1 l milk", "- 1 g saffron"])

    def test_upper_end_of_ranges(self):
        self.assertEqual(self.shop(self.file("a.cook", "- 2-3 leeks\n- 800-1100 g peas\n")), ["- 3 leeks", "- 1.1 kg peas"])

    def test_other_recipes_from_their_own_folder(self):
        self.file("base/pastry.cook", "serves: 6\n- 300 g flour\n- =1 pinch salt\n- 2 @more/crumb.cook\n")
        self.file("base/more/crumb.cook", "- 10 g butter\n")
        path = self.file("a.cook", "serves: 4\n- 1/2 @base/pastry.cook, chilled\n- 100 g flour\n")
        self.assertEqual(self.shop(path), ["- 10 g butter", "- 250 g flour", "- 1 pinches salt"])
        self.assertEqual(self.shop(path + ":12"), ["- 30 g butter", "- 750 g flour", "- 1 pinches salt"])

    def test_other_recipe_without_amount_and_fixed(self):
        self.file("b.cook", "- 3 eggs\n")
        path = self.file("a.cook", "serves: 1\n- @b.cook\n")
        self.assertEqual(self.shop(path + ":4"), ["- 12 eggs"])
        self.assertEqual(self.shop(self.file("c.cook", "serves: 1\n- =1 @b.cook\n") + ":4"), ["- 3 eggs"])

    def test_same_recipe_twice_is_no_circle(self):
        self.file("d.cook", "- 1 eggs\n")
        self.file("b.cook", "- @d.cook\n")
        self.assertEqual(self.shop(self.file("a.cook", "- @d.cook\n- @b.cook\n- 2 @d.cook\n")), ["- 4 eggs"])

    def test_circle_and_missing_recipe_are_problems(self):
        self.file("sub/b.cook", "- @../a.cook\n")
        self.cook("shop", self.file("a.cook", "- 1 egg\n- @sub/b.cook\n"), code=1)
        self.cook("shop", self.file("c.cook", "- 1 egg\n- @none.cook\n"), code=1)
        self.assertIn("none.cook", self.err)

    def test_problem_orders(self):
        self.cook("shop", self.file("a.cook", "- 1 egg\n") + ":4", code=1)
        self.cook("shop", self.file("b.cook", "serves: 4\n- 1 egg\n") + ":0", code=2)

    def test_method_and_comments_are_not_bought(self):
        path = self.file("a.cook", "- 1 egg\n# - 2 kg gold\nAdd {200 ml} milk.\n")
        self.assertEqual(self.shop(path), ["- 1 egg"])
