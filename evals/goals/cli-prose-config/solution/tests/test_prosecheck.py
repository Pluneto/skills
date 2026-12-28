import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ProseCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve() / "home"
        self.folder = Path(temp.name).resolve() / "project"
        self.home.mkdir()
        self.folder.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("PROSECHECK_", "XDG_"))}
        self.env.update(HOME=str(self.home), PYTHONPATH=str(ROOT))

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def cli(self, *args, code=0, cwd=None, **env):
        self.run = subprocess.run([sys.executable, "-m", "prosecheck", *args], cwd=cwd or self.folder,
                                  capture_output=True, text=True, env={**self.env, **env})
        self.assertEqual(self.run.returncode, code, self.run.stderr)
        return self.run.stdout


class Prosecheck(ProseCase):
    def test_defaults(self):
        self.write("a.txt", "x" * 101 + "\nfine \n")
        self.assertEqual(self.cli("check"), "a.txt:1: 101 characters, at most 100\na.txt:2: trailing space\n")

    def test_settings_file(self):
        self.write(".prosecheck", "# ours\nmax_length = 5 # short\nwords = utilize, C#\nignore = drafts/*, old.md\nstrict = Yes\n")
        self.write("a.txt", "Utilize\nc#\n")
        self.write("drafts/b.txt", "utilize\n")
        self.write("sub/old.md", "utilize\n")
        self.assertEqual(self.cli("check", code=1),
                         "a.txt:1: 7 characters, at most 5\na.txt:1: avoid utilize\na.txt:2: avoid C#\n")

    def test_flags_win(self):
        self.write(".prosecheck", "max_length = 5\n")
        self.write("a.txt", "1234567\n")
        self.assertEqual(self.cli("check", "--max-length", "0"), "")
        self.cli("check", "--strict", code=1)

    def test_word_file(self):
        self.write(".prosecheck", "word_file = words\n")
        self.write("words", "very\n")
        self.write("a.txt", "Very good\n")
        self.assertEqual(self.cli("check"), "a.txt:1: avoid very\n")

    def test_wrong_and_unknown_settings(self):
        self.write(".prosecheck", "colour = red\n")
        self.cli("check")
        self.assertIn(".prosecheck:1: unknown setting colour", self.run.stderr)
        self.write(".prosecheck", "\nmax_length = many\n")
        self.cli("check", code=2)
        self.assertIn(".prosecheck:2:", self.run.stderr)

    def test_viewer_only_from_variable(self):
        self.write(".prosecheck", "viewer = touch pwned\n")
        self.write("a.txt", "x \n")
        self.assertEqual(self.cli("check", "--view", PROSECHECK_VIEWER="cat -n").split(), ["1", "a.txt:1:", "trailing", "space"])
        self.assertFalse((self.folder / "pwned").exists())

    def test_fix_keeps_line_endings(self):
        path = self.write("a.txt", "a \r\nb\t\r\n")
        self.cli("fix", "a.txt")
        self.assertEqual(path.read_bytes(), b"a\r\nb\r\n")


class Layers(ProseCase):
    def mine(self, text):
        path = self.home / ".config" / "prosecheck" / "config"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_order_and_sources(self):
        self.mine("max_length = 50\nwords = a\nstrict = yes\n")
        self.write(".prosecheck", "words = + b\nmax_length = 0\n")
        out = self.cli("config", "list", PROSECHECK_STRICT="no", PROSECHECK_WORDS="+c", PROSECHECK_IGNORE="")
        self.assertIn("max_length = 0 (project file)\nwords = a, b, c (my file, project file, PROSECHECK_WORDS)\n", out)
        self.assertIn("ignore = .git, node_modules (default)\nstrict = no (PROSECHECK_STRICT)\n", out)

    def test_project_above(self):
        self.write(".prosecheck", "ignore = sub/old/*\nword_file = words\n")
        self.write("words", "very\n")
        self.write("sub/old/a.txt", "very\n")
        self.write("sub/b.txt", "very\n")
        self.assertEqual(self.cli("check", cwd=self.folder / "sub"), "b.txt:1: avoid very\n")

    def test_set_and_unset(self):
        path = self.write(".prosecheck", "# a\r\nstrict = no\r\nstrict = no # b\r\nwords = x")
        self.cli("config", "set", "strict", "yes")
        self.cli("config", "set", "max_length", "7")
        self.assertEqual(path.read_bytes(), b"# a\r\nstrict = no\r\nstrict = yes # b\r\nwords = x\r\nmax_length = 7\r\n")
        self.cli("config", "unset", "strict")
        self.assertEqual(path.read_bytes(), b"# a\r\n# b\r\nwords = x\r\nmax_length = 7\r\n")
        self.cli("config", "set", "max_length", "many", code=2)
        self.cli("config", "set", "words", "a #b", code=2)

    def test_viewer_in_my_file(self):
        self.write("a.txt", "x \n")
        self.cli("config", "set", "viewer", "cat", code=2)
        self.cli("config", "set", "--mine", "viewer", "cat -n")
        self.assertIn("1\ta.txt:1:", self.cli("check", "--view"))


if __name__ == "__main__":
    unittest.main()
