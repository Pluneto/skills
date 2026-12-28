import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class JotCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def write(self, **files):
        for name, text in files.items():
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "jot", *args], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "JOT": str(self.folder)})
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout


class Jot(JotCase):
    def test_new_and_list(self):
        self.assertEqual(self.cli("new", "projects/Shed"), "projects/Shed.md\n")
        self.cli("new", "projects/Shed.md", code=1)
        self.cli("new", "../Shed", code=1)
        self.assertEqual(self.cli("list"), "projects/Shed.md\n")

    def test_name_links(self):
        self.write(**{"a.md": "[[shed]] ![[x/Shed#Costs|c]] [[Shed 2]] `[[code]]`", "x/Shed.md": "", "x/y/shed.md": ""})
        self.assertEqual(self.cli("links", "a"), "shed -> x/Shed.md\nx/Shed -> x/Shed.md\nShed 2 -> ?\n")

    def test_path_links(self):
        self.write(**{"x/a.md": "[a](../b%20c.md#d) [b](<../b c.md>) ![p](p.png \"P\") [w](https://a.test/b.md) [n](no.md)\n"
                                "```\n[a](../b.md)\n```\n", "b c.md": "", "x/p.png": ""})
        self.assertEqual(self.cli("links", "x/a"),
                         "../b%20c.md -> b c.md\n../b c.md -> b c.md\np.png -> x/p.png\nno.md -> ?\n")

    def test_backlinks_and_check(self):
        self.write(**{"a.md": "[[b]] [[gone]]", "b.md": "[a](a.md)"})
        self.assertEqual(self.cli("backlinks", "b"), "a.md\n")
        self.assertEqual(self.cli("check", code=1), "a.md: gone\n")

    def test_pins(self):
        self.write(**{"a.md": ""})
        self.cli("pin", "a")
        self.cli("pin", "a.md")
        self.assertEqual(self.cli("pins"), "a.md\n")


class Move(JotCase):
    def text(self, name):
        return (self.folder / name).read_bytes().decode()

    def test_note(self):
        self.write(**{"x/Old.md": "[[Old]] [b](../b.md) ![p](p.png)\r\n", "x/p.png": "", "c.md": "[[Other]]",
                      "b.md": "[[old|text]] ![[x/Old#H]] [o](x/Old.md#h) `[[Old]]` [[Older]]"})
        self.cli("pin", "x/Old")
        self.assertEqual(self.cli("mv", "x/Old", "y/z/New (1)", "--dry-run"), "b.md\nx/Old.md\n")
        self.cli("mv", "x/Old", "y/z/New (1)")
        self.assertEqual(self.text("y/z/New (1).md"), "[[New (1)]] [b](../../b.md) ![p](../../x/p.png)\r\n")
        self.assertEqual(self.text("b.md"),
                         "[[New (1)|text]] ![[y/z/New (1)#H]] [o](y/z/New%20%281%29.md#h) `[[Old]]` [[Older]]")
        self.assertEqual(self.cli("pins"), "y/z/New (1).md\n")

    def test_names_that_change_their_meaning(self):
        self.write(**{"x/shed.md": "", "y/z/hut.md": "", "a.md": "[[shed]] [[hut]]"})
        self.cli("mv", "y/z/hut", "shed")
        self.assertEqual(self.text("a.md"), "[[x/shed]] [[shed]]")

    def test_folder(self):
        self.write(**{"x/a.md": "[b](b.md) [c](../c.md)", "x/b.md": "", "x/p.png": "", "c.md": "[[a]] [p](x/p.png) [f](x/)"})
        self.cli("mv", "x", "y/")
        self.assertEqual(self.text("y/x/a.md"), "[b](b.md) [c](../../c.md)")
        self.assertEqual(self.text("c.md"), "[[a]] [p](y/x/p.png) [f](y/x/)")
        self.cli("mv", "y", "y/x/w", code=1)

    def test_refused(self):
        self.write(**{"a.md": "", "b.md": ""})
        for new in ("b", "../c", "/tmp/c"):
            self.cli("mv", "a", new, code=1)
        self.cli("mv", "gone", "c", code=1)
        self.cli("mv", "a", "A")
        self.assertEqual(self.cli("list"), "A.md\nb.md\n")


if __name__ == "__main__":
    unittest.main()
