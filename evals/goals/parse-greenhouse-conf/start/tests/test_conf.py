import subprocess
import sys
import unittest
from pathlib import Path

from conf.check import problems
from conf.parser import ConfError, effective, parse

PROJECT = Path(__file__).resolve().parent.parent


def values(text):
    return {key: setting.value for key, setting in effective(parse(text)).items()}


class Parsing(unittest.TestCase):
    def test_values(self):
        for text, value in (("a = b", "b"), ("a=b # c", "b"), ("a = b#c", "b#c"), ("a = # c", ""), ('a = "x # y" # c', "x # y"),
                            (r'a = "q\"\\\n"', 'q"\\\n'), ("a = 1,\n  # note\n\t2 # c\n", "1, 2"), ("A: b=c", "b=c"), ("a = b\r\n", "b")):
            self.assertEqual(values(text), {"a": value}, text)

    def test_sections_and_last_one_counts(self):
        self.assertEqual(values("a = 1\n[X]\na = 2\n[y.z]\nb = 3\n[x]\nA = 4\n"), {"a": "1", "x.a": "4", "y.z.b": "3"})

    def test_mistakes(self):
        for text in ("hello", " a = 1", "[x\na = 1", 'a = "b', "[x]\n more"):
            self.assertRaises(ConfError, parse, text)


class Checking(unittest.TestCase):
    def check(self, text):
        return [(setting.line, message) for setting, message in problems(effective(parse(text)))]

    def test_problems(self):
        self.assertEqual(self.check("[a]\ntemp_min = 30\ntemp_max = 20\nfan = maybe\nwater = 6:00\nlight = 101\n"),
                         [(2, "temp_min must be below temp_max"), (4, "fan must be yes or no"),
                          (5, "water must be times such as 06:00, 18:00"), (6, "light must be a number from 0 to 100")])

    def test_fine(self):
        self.assertEqual(self.check("temp_min = 5\ntemp_max = 20.5\nwater = 06:00,\n  18:00\nother = x\n"), [])


class Commands(unittest.TestCase):
    def conf(self, *args):
        run = subprocess.run([sys.executable, "-m", "conf", *args], capture_output=True, text=True, cwd=PROJECT, timeout=30)
        return run.returncode, run.stdout, run.stderr

    def test_get(self):
        self.assertEqual(self.conf("get", "examples/house.conf", "North.water"), (0, "06:00, 12:00, 18:00\n", ""))
        self.assertEqual(self.conf("get", "examples/house.conf", "north.fan"), (1, "", "conf: north.fan is not set\n"))
        self.assertEqual(self.conf("get", "examples/house.conf", "a b")[0], 2)

    def test_list_and_check(self):
        self.assertIn("east.shelf.temp_min = 15\n", self.conf("list", "examples/house.conf")[1])
        self.assertEqual(self.conf("check", "examples/house.conf"), (0, "", ""))
