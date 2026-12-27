import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
HOUSE = """# Greenhouse 2, planted in March
name = "Tomatoes # 2"   # as on the door

[north]
temp_min = 12        # frost in May!
temp_max = 28
water    = 06:00, 12:00,
           18:00

; the shelf by the door
[east.shelf]
Temp_Min: 15
fan = yes
"""


class Conf(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return str(path)

    def text(self, path):
        return Path(path).read_bytes().decode("utf-8")

    def conf(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "conf", *args], capture_output=True, cwd=PROJECT, timeout=30)
        self.err = run.stderr.decode("utf-8")
        self.assertNotIn("Traceback", self.err)
        self.assertEqual(run.returncode, code, self.err)
        return run.stdout.decode("utf-8")

    def get(self, path, key):
        return self.conf("get", path, key)[:-1]

    def listed(self, path):
        return self.conf("list", path).splitlines()


class Set(Conf):
    def test_only_the_value_changes(self):
        path = self.file("house.conf", HOUSE)
        for key, value, old, new in (("north.temp_min", "-3.5", "temp_min = 12        #", "temp_min = -3.5        #"),
                                     ("east.shelf.temp_min", "16", "Temp_Min: 15", "Temp_Min: 16")):
            before = self.text(path)
            self.conf("set", path, key, value)
            self.assertEqual(self.text(path), before.replace(old, new))

    def test_quoted_value_with_a_comment_behind(self):
        path = self.file("house.conf", HOUSE)
        self.conf("set", path, "name", "Peas # 3")
        self.assertEqual(self.text(path), HOUSE.replace("Tomatoes # 2", "Peas # 3"))

    def test_value_over_several_lines(self):
        path = self.file("house.conf", HOUSE)
        self.conf("set", path, "north.water", "07:00")
        self.assertEqual(self.text(path), HOUSE.replace("06:00, 12:00,\n           18:00\n", "07:00\n"))

    def test_get_gives_back_any_value(self):
        for value in ("", " padded ", "a # b", "#a0c040", 'say "hi"', '"', "two\nlines", "C:\\new", 'x # "\\n"', "a#b; c", "=", "Grüße"):
            path = self.file("a.conf", "[s]\nk = 1 # c\nz = 2\n")
            self.conf("set", path, "s.k", value)
            self.assertEqual(self.get(path, "s.k"), value)
            self.assertEqual(self.get(path, "s.z"), "2")
            self.conf("set", path, "s.new", value)
            self.assertEqual(self.get(path, "s.new"), value)

    def test_empty_value_before(self):
        for text in ("k =\nz = 1\n", "k = # none yet\nz = 1\n", 'k = ""\nz = 1\n'):
            path = self.file("a.conf", text)
            self.conf("set", path, "k", "5")
            self.assertEqual(self.listed(path), ["k = 5", "z = 1"])
            self.assertEqual("# none yet" in self.text(path), "# none yet" in text)

    def test_the_last_of_several_is_changed(self):
        path = self.file("a.conf", "[a]\nk = 1\n[b]\nk = 2\n[A]\nK = 3\n")
        self.conf("set", path, "a.k", "4")
        self.assertEqual(self.text(path), "[a]\nk = 1\n[b]\nk = 2\n[A]\nK = 4\n")

    def test_new_setting_joins_its_section(self):
        path = self.file("house.conf", HOUSE)
        self.conf("set", path, "north.light", "40")
        lines = self.text(path).splitlines()
        added = next(n for n, line in enumerate(lines) if line.startswith("light"))
        self.assertEqual("\n".join(lines[:added] + lines[added + 1:]) + "\n", HOUSE)
        self.assertIn("18:00", lines[added - 1])

    def test_new_section_goes_to_the_end(self):
        for end in ("\n", ""):
            text = HOUSE.rstrip("\n") + end
            path = self.file("house.conf", text)
            self.conf("set", path, "West.light", "40")
            self.assertTrue(self.text(path).startswith(text))
            self.assertEqual(self.get(path, "west.light"), "40")
            self.assertEqual(self.get(path, "east.shelf.fan"), "yes")

    def test_new_setting_outside_the_sections(self):
        path = self.file("a.conf", "[a]\nk = 1\n")
        self.conf("set", path, "name", "x")
        self.assertEqual(sorted(self.listed(path)), ["a.k = 1", "name = x"])

    def test_windows_line_ends(self):
        path = self.file("house.conf", HOUSE.replace("\n", "\r\n"))
        self.conf("set", path, "north.temp_min", "13")
        self.assertEqual(self.text(path), HOUSE.replace("= 12  ", "= 13  ").replace("\n", "\r\n"))
        self.conf("set", path, "north.light", "40")
        self.assertEqual(self.text(path).count("\n"), self.text(path).count("\r\n"))

    def test_refuses_what_check_complains_about(self):
        path = self.file("house.conf", HOUSE)
        for key, value in (("north.temp_min", "warm"), ("north.light", "101"), ("north.temp_max", "11"), ("north.temp_min", "28")):
            self.conf("set", path, key, value, code=1)
            self.assertTrue(self.err.strip())
            self.assertEqual(self.text(path), HOUSE)

    def test_older_problem_elsewhere_does_not_matter(self):
        path = self.file("house.conf", HOUSE.replace("fan = yes", "fan = maybe"))
        self.conf("set", path, "north.temp_min", "13")
        self.assertEqual(self.get(path, "north.temp_min"), "13")

    def test_link_and_permissions_stay(self):
        real = self.file("data/real.conf", HOUSE)
        os.chmod(real, 0o640)
        link = self.folder / "greenhouse.conf"
        link.symlink_to(real)
        self.conf("set", str(link), "north.temp_min", "13")
        self.conf("unset", str(link), "north.temp_max")
        self.assertTrue(link.is_symlink())
        self.assertEqual(os.stat(real).st_mode & 0o777, 0o640)
        self.assertEqual(self.text(real), HOUSE.replace("= 12  ", "= 13  ").replace("temp_max = 28\n", ""))

    def test_several_at_the_same_second(self):
        path = self.file("a.conf", "[a]\nk = 1\n")
        runs = [subprocess.Popen([sys.executable, "-m", "conf", "set", path, f"a.k{n}", str(n)], cwd=PROJECT) for n in range(16)]
        self.assertEqual([run.wait(60) for run in runs], [0] * 16)
        self.assertEqual(sorted(self.listed(path)), sorted(["a.k = 1", *(f"a.k{n} = {n}" for n in range(16))]))


class Unset(Conf):
    def test_removes_every_line_of_it(self):
        path = self.file("a.conf", "[a]\nK = 1,\n    2\n# about k\n[b]\nk = 5\n[a]\nk: 3 # c\nz = 4\n")
        self.conf("unset", path, "a.k")
        self.assertEqual(self.text(path), "[a]\n# about k\n[b]\nk = 5\n[a]\nz = 4\n")
        self.conf("get", path, "a.k", code=1)

    def test_not_set(self):
        path = self.file("house.conf", HOUSE)
        self.conf("unset", path, "north.light", code=1)
        self.assertEqual(self.text(path), HOUSE)


class Include(Conf):
    def house(self, first="", last=""):
        self.shared = self.file("shared/north.conf", "name = Shared\n[north]\ntemp_min = 5\nlight = 50\n")
        return self.file("house.conf", f"[north]\n{first}include shared/north.conf\n{last}")

    def test_last_one_counts_across_files(self):
        path = self.house("temp_min = 1\nfan = no\n", "light = 60\n")
        self.assertEqual(sorted(self.listed(path)), ["name = Shared", "north.fan = no", "north.light = 60", "north.temp_min = 5"])

    def test_nested_from_their_own_folder(self):
        self.file("shared/deep/more.conf", "[x]\na = 1\n")
        self.file("shared/north.conf", "include deep/more.conf\nb = 2\n")
        path = self.file("house.conf", "include shared/north.conf\n[y]\ninclude shared/deep/more.conf\nc = 3\n")
        self.assertEqual(sorted(self.listed(path)), ["b = 2", "x.a = 1", "y.c = 3"])

    def test_origin_and_check_name_the_right_file(self):
        path = self.house("temp_min = 1\n", "light = 101\n")
        self.assertEqual(sorted(self.conf("list", path, "--origin").splitlines()),
                         sorted([f"{self.shared}:1: name = Shared", f"{self.shared}:3: north.temp_min = 5", f"{path}:4: north.light = 101"]))
        self.file("shared/north.conf", "\n[north]\nfan = maybe\n")
        self.assertEqual(sorted(line.split(": ")[0] for line in self.conf("check", path, code=1).splitlines()), sorted([f"{path}:4", f"{self.shared}:3"]))

    def test_problems_name_the_include_line(self):
        path = self.file("a.conf", "\ninclude none.conf\n")
        self.conf("get", path, "x", code=1)
        self.assertIn(f"{path}:2", self.err)
        path, other = self.file("a.conf", "k = 1\ninclude sub/b.conf\n"), self.file("sub/b.conf", "\n\ninclude ../a.conf\n")
        self.conf("list", path, code=1)
        self.assertIn("b.conf:3", self.err)

    def test_set_wins_over_a_later_include(self):
        for first in ("temp_min = 1\n", ""):
            path = self.house(first)
            before = self.text(self.shared)
            self.conf("set", path, "north.temp_min", "9")
            self.assertEqual(self.get(path, "north.temp_min"), "9")
            self.assertEqual(self.get(path, "north.light"), "50")
            self.assertEqual(self.text(self.shared), before)

    def test_unset_refuses_what_an_included_file_sets(self):
        path = self.house("temp_min = 1\n", "light = 60\nfan = no\n")
        before = self.text(path)
        for key in ("north.temp_min", "north.light", "name"):
            self.conf("unset", path, key, code=1)
            self.assertIn("north.conf", self.err)
            self.assertEqual(self.text(path), before)
        self.conf("unset", path, "north.fan")
        self.assertEqual(self.text(path), before.replace("fan = no\n", ""))

    def test_setting_called_include_still_works(self):
        path = self.file("a.conf", "include = all\n[a]\ninclude: some\n")
        self.assertEqual(self.listed(path), ["include = all", "a.include = some"])
        self.conf("set", path, "a.include", "none")
        self.assertEqual(self.get(path, "a.include"), "none")
