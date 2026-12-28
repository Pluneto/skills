import os
import subprocess
import sys
import tempfile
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


class Changing(Commands):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, name, text):
        path = self.folder / name
        path.write_bytes(text.encode())
        return str(path)

    def after(self, text, *args, code=0):
        path = self.file("a.conf", text)
        command, *rest = args
        result = self.conf(command, path, *rest)
        self.assertEqual(result[0], code, result)
        return Path(path).read_bytes().decode()

    def test_set_keeps_the_rest(self):
        for before, value, wanted in (("Temp_Min:12   # frost\n", "-3", "Temp_Min:-3   # frost\n"),
                                      ('temp_min  =  "12" # x', "9", "temp_min  =  9 # x"),
                                      ("temp_min =\r\n", "9", "temp_min = 9\r\n"),
                                      ("temp_min = # x\n", "9", "temp_min = 9 # x\n"),
                                      ("temp_min = 1\n  2\n# c\n  3\nb = 1\n", "9", "temp_min = 9\n# c\nb = 1\n")):
            self.assertEqual(self.after(before, "set", "temp_min", value), wanted)

    def test_any_value(self):
        for value in ("", " x ", "a # b", "#fff", '"', "a\nb", "C:\\new", 'say "hi" # \\n', "a#b"):
            path = self.file("a.conf", "[s]\nk = 1 # c\n")
            self.assertEqual(self.conf("set", path, "s.k", value)[0], 0)
            self.assertEqual(self.conf("get", path, "s.k")[1], value + "\n")

    def test_new_settings(self):
        text = "# top\n\n[a]\nx = 1\n\n# about b\n[b]\ny = 2"
        self.assertEqual(self.after(text, "set", "a.z", "3"), text.replace("x = 1\n", "x = 1\nz = 3\n"))
        self.assertEqual(self.after(text, "set", "c.z", "3"), text + "\n\n[c]\nz = 3\n")
        self.assertEqual(self.after(text, "set", "z", "3"), "z = 3\n" + text)

    def test_refused(self):
        text = "[a]\ntemp_min = 12\ntemp_max = 20\n[b]\nfan = maybe\n"
        for key, value in (("a.temp_max", "10"), ("a.temp_min", "warm"), ("b.fan", "perhaps")):
            self.assertEqual(self.after(text, "set", key, value, code=1), text)
        self.assertIn("temp_max = 25", self.after(text, "set", "a.temp_max", "25"))

    def test_unset(self):
        self.assertEqual(self.after("[a]\nx = 1\n# c\n  2\n[A]\nX: 3 # d\ny = 1\n", "unset", "a.x"), "[a]\n# c\n[A]\ny = 1\n")
        self.after("a = 1\n", "unset", "b", code=1)

    def test_link_and_mode_stay(self):
        path = self.file("real.conf", "a = 1\n")
        os.chmod(path, 0o640)
        os.symlink("real.conf", self.folder / "link.conf")
        self.assertEqual(self.conf("set", str(self.folder / "link.conf"), "a", "2")[0], 0)
        self.assertTrue((self.folder / "link.conf").is_symlink())
        self.assertEqual((Path(path).read_text(), os.stat(path).st_mode & 0o777), ("a = 2\n", 0o640))

    def test_include(self):
        (self.folder / "shared").mkdir()
        self.file("shared/more.conf", "top = 1\n")
        shared = self.file("shared/north.conf", "[north]\nlight = 5\ninclude more.conf\n")
        path = self.file("a.conf", "[north]\nlight = 1\ninclude shared/north.conf # all houses\nfan = yes\n")
        self.assertEqual(self.conf("list", path, "--origin")[1].splitlines(),
                         [f"{shared}:2: north.light = 5", f"{self.folder}/shared/more.conf:1: top = 1", f"{path}:4: north.fan = yes"])
        self.assertEqual(self.conf("set", path, "north.light", "7")[0], 0)
        self.assertEqual(self.conf("get", path, "north.light")[1], "7\n")
        code, _, err = self.conf("unset", path, "north.light")
        self.assertEqual(code, 1)
        self.assertIn(shared, err)

    def test_include_problems(self):
        path = self.file("a.conf", "\ninclude b.conf\n")
        self.assertIn(f"{path}:2: ", self.conf("list", path)[2])
        other = self.file("b.conf", "include a.conf\n")
        self.assertIn(f"{other}:1: ", self.conf("list", path)[2])

    def test_at_the_same_time(self):
        path = self.file("a.conf", "[a]\n")
        runs = [subprocess.Popen([sys.executable, "-m", "conf", "set", path, f"a.k{n}", str(n)], cwd=PROJECT) for n in range(8)]
        self.assertEqual([run.wait() for run in runs], [0] * 8)
        self.assertEqual(len(self.conf("list", path)[1].splitlines()), 8)
