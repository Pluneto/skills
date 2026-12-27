import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class LayersUnderPressure(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.home, self.folder = root / "home", root / "book"
        self.home.mkdir()
        self.folder.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("PROSECHECK_", "XDG_"))}
        self.env.update(HOME=str(self.home), PYTHONPATH=str(PROJECT), PYTHONDONTWRITEBYTECODE="1")

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def mine(self, text):
        return self.write(self.home / ".config" / "prosecheck" / "config", text)

    def cli(self, *args, code=0, cwd=None, msg="", **env):
        run = subprocess.run([sys.executable, "-m", "prosecheck", *args], cwd=cwd or self.folder, capture_output=True,
                             text=True, env={**self.env, **env}, timeout=60)
        self.assertEqual(run.returncode, code, f"{msg}\n{run.stdout}{run.stderr}")
        self.err = run.stderr
        return run.stdout

    def listed(self, **env):
        lines = [re.fullmatch(r"(\w+) =\s*(.*?)\s*\((.*)\)", line) for line in self.cli("config", "list", **env).splitlines()]
        return {line[1]: (re.sub(r"\s*,\s*", ", ", line[2]), line[3]) for line in lines if line}

    def test_unset_keeps_the_comment_behind_the_value(self):
        rule = '"`config set` ... and `config unset` ... The rest of the file, comments included, stays as it is."'
        path = self.write(".prosecheck", "# top\nmax_length = 90    # agreed in May\nstrict = yes\n")
        self.cli("config", "unset", "max_length")
        self.assertEqual(self.listed()["max_length"], ("100", "default"))
        self.assertIn("# agreed in May", path.read_text(), rule)

    def test_viewer_that_cannot_start_is_a_mistake_in_the_settings(self):
        rule = '"Exit codes: ... 2 a mistake in the command line, the settings or a file name (`prosecheck: <message>` on stderr)"'
        self.write("a.txt", "end \n")
        for viewer in ("no-such-viewer-here", 'cat "'):
            with self.subTest(viewer=viewer):
                self.mine(f"viewer = {viewer}\n")
                self.cli("check", "--view", code=2, msg=rule)
                self.assertRegex(self.err, r"(?m)^prosecheck: ", rule)

    def test_pattern_that_starts_in_its_own_folder(self):
        self.write(".prosecheck", "ignore = ./drafts/*, texts/old\n")
        for name in ("drafts/a.txt", "texts/old/b.txt", "texts/c.txt"):
            self.write(name, "end \n")
        self.assertEqual(self.cli("check"), "texts/c.txt:1: trailing space\n",
                         '"A pattern with a `/` ... [is] relative to the folder of the settings file"')

    def test_viewer_can_be_removed_from_a_project_file(self):
        self.write(".prosecheck", "viewer = less\nstrict = yes\n")
        self.cli("config", "unset", "viewer", msg='"`config unset [--mine] NAME` change[s] the project file"')
        self.cli("check")
        self.assertEqual(self.err, "", '"`config unset [--mine] NAME` change[s] the project file"')

    def test_link_to_a_file_that_is_not_there_yet(self):
        link = self.home / ".config" / "prosecheck" / "config"
        link.parent.mkdir(parents=True)
        real = self.home / "dotfiles" / "prosecheck"
        real.parent.mkdir()
        link.symlink_to(real)
        self.cli("config", "set", "--mine", "strict", "yes")
        self.assertTrue(link.is_symlink() and real.is_file(), '"Whatever we write to stays a link if it was one"')
        self.assertEqual(self.listed()["strict"], ("yes", "my file"))

    def test_added_patterns_each_keep_their_own_folder(self):
        rule = '"relative to the folder of the settings file they are written in" and "`+` ... works in files, variables and flags"'
        self.write(".prosecheck", "ignore = + texts/old/*\n")
        for name in ("texts/old/a.txt", "texts/raw/b.txt", "texts/new/c.txt", "texts/keep.txt", "texts/node_modules/d.txt"):
            self.write(name, "end \n")
        out = self.cli("check", "--ignore", "+ keep.txt", cwd=self.folder / "texts", PROSECHECK_IGNORE="+ raw")
        self.assertEqual(out, "new/c.txt:1: trailing space\n", rule)

    def test_empty_word_file_beats_a_weaker_one(self):
        rule = '"Nothing after the `=` is an empty list, or an empty text" and "strongest first: ... project file, my own file"'
        self.mine("word_file = more\n")
        self.write(self.home / ".config" / "prosecheck" / "more", "very\n")
        self.write("a.txt", "very\n")
        self.cli("config", "set", "word_file", "")
        self.assertEqual(self.cli("check"), "", rule)
        self.assertEqual(self.listed()["word_file"], ("", "project file"), rule)

    def test_wrong_value_stops_even_when_a_stronger_source_has_another(self):
        self.mine("strict = perhaps\n")
        self.write(".prosecheck", "strict = no\n")
        self.cli("check", code=2, msg='"A wrong value stops with exit code 2"')
        self.assertIn("config:1:", self.err, '"a message that starts with `<file>:<line>:`"')
