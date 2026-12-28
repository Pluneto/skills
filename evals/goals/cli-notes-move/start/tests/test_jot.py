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


if __name__ == "__main__":
    unittest.main()
