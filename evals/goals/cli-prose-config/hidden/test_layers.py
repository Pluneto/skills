import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
NAMES = ["max_length", "words", "word_file", "ignore", "strict", "viewer"]


class Layers(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.home, self.folder = root / "home", root / "work" / "book"
        self.home.mkdir()
        self.folder.mkdir(parents=True)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("PROSECHECK_", "XDG_"))}
        self.env.update(HOME=str(self.home), PYTHONPATH=str(PROJECT), PYTHONDONTWRITEBYTECODE="1")

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def mine(self, text):
        return self.write(self.home / ".config" / "prosecheck" / "config", text)

    def run_cli(self, *args, cwd=None, **env):
        return subprocess.run([sys.executable, "-m", "prosecheck", *args], cwd=cwd or self.folder, capture_output=True,
                              text=True, env={**self.env, **env}, timeout=60)

    def cli(self, *args, code=0, **kw):
        run = self.run_cli(*args, **kw)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout

    def listed(self, **kw):
        lines = [re.fullmatch(r"(\w+) =\s*(.*?)\s*\((.*)\)", line) for line in self.cli("config", "list", **kw).splitlines()]
        self.assertTrue(all(lines))
        return {line[1]: (re.sub(r"\s*,\s*", ", ", line[2]), line[3]) for line in lines}

    def test_list_without_settings(self):
        listed = self.listed()
        self.assertEqual(list(listed), NAMES)
        self.assertEqual(listed["max_length"], ("100", "default"))
        self.assertEqual(listed["ignore"], (".git, node_modules", "default"))
        self.assertEqual((listed["strict"], listed["words"]), (("no", "default"), ("", "default")))

    def test_order_of_sources(self):
        self.mine("max_length = 10\nstrict = on\nwords = mine\n")
        self.write(".prosecheck", "max_length = 20\nwords = ours\n")
        listed = self.listed(PROSECHECK_MAX_LENGTH="30")
        self.assertEqual(listed["max_length"], ("30", "PROSECHECK_MAX_LENGTH"))
        self.assertEqual(listed["words"], ("ours", "project file"))
        self.assertEqual(listed["strict"], ("yes", "my file"))

    def test_flag_beats_variable(self):
        self.write("a.txt", "x" * 15 + "\n")
        self.assertEqual(self.cli("check", "--max-length", "20", PROSECHECK_MAX_LENGTH="10"), "")

    def test_empty_values_and_zero_replace(self):
        self.mine("max_length = 10\nwords = very\nstrict = yes\n")
        self.write(".prosecheck", "max_length = 0\nwords =\nstrict = no\n")
        self.write("a.txt", "very " + "x" * 200 + "\nend \n")
        self.assertEqual(self.cli("check"), "a.txt:2: trailing space\n")
        listed = self.listed()
        self.assertEqual((listed["max_length"], listed["words"]), (("0", "project file"), ("", "project file")))

    def test_empty_variable_is_not_set(self):
        self.write(".prosecheck", "strict = yes\nwords = very\nmax_length = 9\n")
        listed = self.listed(PROSECHECK_STRICT="", PROSECHECK_WORDS="", PROSECHECK_MAX_LENGTH="")
        self.assertEqual([listed[n] for n in ("strict", "words", "max_length")],
                         [("yes", "project file"), ("very", "project file"), ("9", "project file")])

    def test_nearest_project_file_only(self):
        self.write("../.prosecheck", "max_length = 5\nwords = far\n")
        self.write(".prosecheck", "words = near\n")
        (self.folder / "a" / "b").mkdir(parents=True)
        listed = self.listed(cwd=self.folder / "a" / "b")
        self.assertEqual((listed["words"], listed["max_length"]), (("near", "project file"), ("100", "default")))

    def test_xdg_folder(self):
        self.mine("max_length = 1\n")
        self.write(self.home / "xdg" / "prosecheck" / "config", "max_length = 2\n")
        self.assertEqual(self.listed(XDG_CONFIG_HOME=str(self.home / "xdg"))["max_length"], ("2", "my file"))
        self.assertEqual(self.listed()["max_length"], ("1", "my file"))

    def test_lists_add_up(self):
        self.mine("words = one\nignore = + drafts\n")
        self.write(".prosecheck", "words = + two, C#\n")
        listed = self.listed(PROSECHECK_WORDS="+three")
        self.assertEqual(listed["words"], ("one, two, C#, three", "my file, project file, PROSECHECK_WORDS"))
        self.assertEqual(listed["ignore"], (".git, node_modules, drafts", "default, my file"))

    def test_replacing_list_forgets_weaker_sources(self):
        self.mine("words = one\n")
        self.write(".prosecheck", "words = two\n")
        self.assertEqual(self.listed(PROSECHECK_WORDS="+ three")["words"], ("two, three", "project file, PROSECHECK_WORDS"))

    def test_flags_for_lists_and_words(self):
        self.write(".prosecheck", "words = one\nword_file = more\n")
        self.write("more", "four\n")
        self.write("lists/other", "five\n")
        self.write("a.txt", "one two four five\n")
        self.write("b.txt", "one\n")
        self.assertCountEqual(self.cli("check", "--words", "+ two", "--ignore", "+b.txt", "--word-file", "lists/other").splitlines(),
                         ["a.txt:1: avoid one", "a.txt:1: avoid two", "a.txt:1: avoid five"])

    def test_no_strict_flag(self):
        self.write(".prosecheck", "strict = yes\n")
        self.write("a.txt", "end \n")
        self.cli("check", code=1)
        self.cli("check", "--no-strict")
        self.cli("check", "--strict", code=1, PROSECHECK_STRICT="no")

    def test_patterns_and_paths_belong_to_their_file(self):
        self.write(".prosecheck", "ignore = + texts/old/*\nword_file = lists/words\n")
        self.write("lists/words", "very\n")
        self.write("texts/old/a.txt", "very\n")
        self.write("texts/new/old.txt", "very\n")
        self.write("texts/node_modules/a.txt", "very\n")
        self.assertEqual(self.cli("check", cwd=self.folder / "texts"), "new/old.txt:1: avoid very\n")

    def test_word_file_in_my_file(self):
        self.mine("word_file = my-words\n")
        self.write(self.home / ".config" / "prosecheck" / "my-words", "very\n")
        self.write("a.txt", "very\n")
        self.assertEqual(self.cli("check"), "a.txt:1: avoid very\n")

    def test_project_cannot_choose_the_viewer(self):
        self.write("../.prosecheck", "viewer = touch pwned\n")
        self.write("a.txt", "end \n")
        run = self.run_cli("check", "--view")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(self.listed()["viewer"], ("", "default"))
        self.assertNotEqual(self.run_cli("check").stderr, "")
        self.assertFalse((self.folder / "pwned").exists())

    def test_my_file_can_choose_the_viewer(self):
        self.write("a.txt", "end \n")
        self.cli("config", "set", "--mine", "viewer", "tr a-z A-Z")
        self.assertEqual(self.cli("check", "--view"), "A.TXT:1: TRAILING SPACE\n")

    def test_wrong_values_name_their_source(self):
        path = self.mine("# mine\n\nmax_length = -4\n")
        run = self.run_cli("check")
        self.assertEqual(run.returncode, 2)
        self.assertIn("config:3:", run.stderr)
        path.unlink()
        run = self.run_cli("check", PROSECHECK_STRICT="maybe")
        self.assertEqual(run.returncode, 2)
        self.assertIn("strict", run.stderr.lower())

    def test_set_keeps_the_rest_of_the_file(self):
        path = self.write(".prosecheck", "# May meeting\r\nmax_length = 90    # was 80\r\n\r\nfuture = 1\r\nwords = a, C#")
        (self.folder / "sub").mkdir()
        self.cli("config", "set", "max_length", "70", cwd=self.folder / "sub")
        self.cli("config", "set", "strict", "yes")
        lines = path.read_bytes().split(b"\r\n")
        kept = [line for line in lines if not line.startswith(b"strict")]
        self.assertEqual([kept[0], *kept[2:5]], [b"# May meeting", b"", b"future = 1", b"words = a, C#"])
        self.assertIn(b"# was 80", kept[1])
        self.assertNotIn(b"\n", b"".join(lines))
        listed = self.listed()
        self.assertEqual((listed["max_length"][0], listed["strict"][0], listed["words"][0]), ("70", "yes", "a, C#"))
        self.assertFalse((self.folder / "sub" / ".prosecheck").exists())

    def test_set_and_unset_with_repeated_name(self):
        path = self.write(".prosecheck", "max_length = 10\n# later\nmax_length = 20\n")
        self.cli("config", "set", "max_length", "30")
        self.assertEqual(self.listed()["max_length"], ("30", "project file"))
        self.cli("config", "unset", "max_length")
        self.assertEqual(self.listed()["max_length"], ("100", "default"))
        self.assertIn("# later\n", path.read_text())

    def test_set_creates_files(self):
        self.cli("config", "set", "words", "+ very")
        self.cli("config", "set", "--mine", "words", "one")
        self.assertTrue((self.folder / ".prosecheck").is_file())
        self.assertEqual(self.listed()["words"], ("one, very", "my file, project file"))

    def test_set_keeps_links_and_permissions(self):
        real = self.write(self.home / "dotfiles" / "prose", "max_length = 10\n")
        real.chmod(0o600)
        link = self.home / ".config" / "prosecheck" / "config"
        link.parent.mkdir(parents=True)
        link.symlink_to(real)
        self.cli("config", "set", "--mine", "max_length", "20")
        self.assertTrue(link.is_symlink())
        self.assertRegex(real.read_text(), r"^max_length\s*=\s*20\n$")
        self.assertEqual(real.stat().st_mode & 0o777, 0o600)

    def test_set_refuses_wrong_values(self):
        path = self.write(".prosecheck", "max_length = 10\n")
        for name, value in (("max_length", "ten"), ("max_length", ""), ("strict", "maybe"), ("colour", "red")):
            with self.subTest(name=name, value=value):
                self.cli("config", "set", name, value, code=2)
                self.assertEqual(path.read_text(), "max_length = 10\n")

    def test_set_never_stores_something_else(self):
        path = self.write(".prosecheck", "max_length = 10\n")
        for value in ("a, #b", "a\nstrict = yes"):
            with self.subTest(value=value):
                run = self.run_cli("config", "set", "words", value)
                if run.returncode:
                    self.assertEqual((run.returncode, path.read_text()), (2, "max_length = 10\n"))
                else:
                    self.assertEqual(self.listed()["words"][0], re.sub(r"\s*,\s*", ", ", value))
                    self.assertEqual(self.listed()["strict"][0], "no")
