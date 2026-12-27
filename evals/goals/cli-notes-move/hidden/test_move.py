import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Move(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "notes"
        self.folder.mkdir()

    def write(self, files):
        for name, text in files.items():
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())

    def text(self, name):
        return (self.folder / name).read_bytes().decode()

    def all(self):
        return {p.relative_to(self.folder).as_posix(): p.read_bytes().decode() for p in self.folder.rglob("*") if p.is_file()}

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "jot", *args], cwd=PROJECT, capture_output=True, text=True,
                             encoding="utf-8", timeout=60,
                             env={**os.environ, "JOT": str(self.folder), "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout

    def leads_to(self, note):
        return [line.rsplit(" -> ", 1)[1] for line in self.cli("links", note).splitlines()]

    def test_rename_updates_name_links(self):
        self.write({"Shed.md": "", "a.md": "See [[Shed]], [[shed|the shed]], [[Shed#Costs]] and ![[SHED#Costs|x]]. [[Shed 2]]"})
        self.cli("mv", "Shed", "Hut.md")
        self.assertEqual(self.all(), {"Hut.md": "", "a.md": "See [[Hut]], [[Hut|the shed]], [[Hut#Costs]] and ![[Hut#Costs|x]]. [[Shed 2]]"})

    def test_rename_updates_path_links(self):
        self.write({"x/My shed.md": "", "y/a.md": '[s](../x/My%20shed.md#costs "The shed") [t](<../x/My shed.md>) [u](https://a.test/My%20shed.md)'})
        self.cli("mv", "x/My shed", "x/Big hut")
        text = self.text("y/a.md")
        self.assertEqual(text, '[s](../x/Big%20hut.md#costs "The shed") [t](<../x/Big hut.md>) [u](https://a.test/My%20shed.md)')

    def test_brackets_in_new_name(self):
        self.write({"shed.md": "", "a.md": "[s](shed.md) [t](<shed.md>) end"})
        self.cli("mv", "shed", "shed (old) 100%25")
        self.assertEqual(self.leads_to("a"), ["shed (old) 100%25.md"] * 2)
        self.assertTrue(self.text("a.md").endswith(" end"))

    def test_moving_keeps_links_of_the_note(self):
        self.write({"x/shed.md": "[b](b.md) [c](../c.md#h) ![p](img/p.png) [[b]] [self](shed.md) [me](#top) [gone](gone.md)",
                    "x/b.md": "", "c.md": "", "x/img/p.png": ""})
        self.cli("mv", "x/shed", "y/z/")
        self.assertEqual(self.leads_to("y/z/shed"), ["x/b.md", "c.md", "x/img/p.png", "x/b.md", "y/z/shed.md", "?"])
        self.assertIn("[[b]]", self.text("y/z/shed.md"))
        self.assertTrue(self.text("y/z/shed.md").endswith("[me](#top) [gone](gone.md)"))

    def test_links_that_still_work_stay_as_written(self):
        self.write({"x/shed.md": "[b](./b.md) [[SHED]]", "x/b.md": "", "a.md": "[[ shed ]] and [[Shed|s]]"})
        before = self.text("a.md"), self.text("x/shed.md")
        self.cli("mv", "x/shed", "shed")
        self.assertEqual(self.text("a.md"), before[0])
        self.assertEqual(self.text("shed.md"), "[b](x/b.md) [[SHED]]")

    def test_moved_note_takes_over_a_name(self):
        self.write({"x/shed.md": "", "y/hut.md": "", "a.md": "[[shed]] [[shed|s]] [[hut]]"})
        self.cli("mv", "y/hut", "shed")
        self.assertEqual(self.text("a.md"), "[[x/shed]] [[x/shed|s]] [[shed]]")

    def test_moving_deeper_changes_who_has_the_name(self):
        self.write({"shed.md": "", "x/shed.md": "", "a.md": "[[shed]] [[x/shed]]"})
        self.cli("mv", "shed", "p/q/shed")
        self.assertEqual(self.leads_to("a"), ["p/q/shed.md", "x/shed.md"])
        self.assertEqual(self.text("a.md"), "[[p/q/shed]] [[x/shed]]")

    def test_name_alone_is_not_enough(self):
        self.write({"b/hut.md": "", "x/shed.md": "", "a.md": "[[shed]] [[hut]]"})
        self.cli("mv", "x/shed", "x/hut")
        self.assertEqual(self.text("a.md"), "[[x/hut]] [[hut]]")

    def test_code_is_left_alone(self):
        code = "`[[shed]]` ``[s](shed.md) ` ``\n\n~~~~\n[[shed]]\n~~~\n[s](shed.md)\n~~~~\n"
        self.write({"shed.md": "", "a.md": code + "[[shed]]\n```\n[[shed]]\n"})
        self.cli("mv", "shed", "hut")
        self.assertEqual(self.text("a.md"), code + "[[hut]]\n```\n[[shed]]\n")

    def test_line_endings_and_permissions(self):
        self.write({"x/shed.md": "one\r\n[a](../a.md)\r\n", "a.md": "one\r\n[[shed]]\r\ntwo\n"})
        (self.folder / "a.md").chmod(0o600)
        (self.folder / "x/shed.md").chmod(0o600)
        self.cli("mv", "x/shed", "hut")
        self.assertEqual((self.text("hut.md"), self.text("a.md")), ("one\r\n[a](a.md)\r\n", "one\r\n[[hut]]\r\ntwo\n"))
        self.assertEqual([(self.folder / n).stat().st_mode & 0o777 for n in ("a.md", "hut.md")], [0o600, 0o600])

    def test_unchanged_notes_are_not_written(self):
        self.write({"shed.md": "", "a.md": "[[shed]]", "b.md": "[[a]] [a](a.md) [[gone]]", ".jot/pins.json": '["b.md"]'})
        for name in ("b.md", ".jot/pins.json", "shed.md"):
            os.utime(self.folder / name, (1000, 1000))
        self.cli("mv", "shed", "hut")
        self.assertEqual([(self.folder / n).stat().st_mtime for n in ("b.md", ".jot/pins.json", "hut.md")], [1000, 1000, 1000])

    def test_folder_with_everything_in_it(self):
        self.write({"x/shed.md": "[b](sub/b.md) [c](../c.md) [[b]]", "x/sub/b.md": "[s](../shed.md) ![p](p.png)", "x/sub/p.png": "",
                    "c.md": "[[shed]] [[x/sub/b|B]] [s](x/shed.md) ![p](x/sub/p.png) [all](x/sub/)"})
        self.cli("mv", "x", "deep/er/y")
        self.assertEqual(sorted(self.all()), ["c.md", "deep/er/y/shed.md", "deep/er/y/sub/b.md", "deep/er/y/sub/p.png"])
        self.assertEqual(self.text("deep/er/y/shed.md"), "[b](sub/b.md) [c](../../../c.md) [[b]]")
        self.assertEqual(self.text("deep/er/y/sub/b.md"), "[s](../shed.md) ![p](p.png)")
        self.assertEqual(self.leads_to("c"), ["deep/er/y/shed.md", "deep/er/y/sub/b.md", "deep/er/y/shed.md",
                                              "deep/er/y/sub/p.png", "deep/er/y/sub"])
        self.assertTrue(self.text("c.md").startswith("[[shed]] [[deep/er/y/sub/b|B]] "))

    def test_folder_into_folder(self):
        self.write({"x/shed.md": "[[xx/a]]", "xx/a.md": "[[x/shed]]", "z/c.md": ""})
        self.cli("mv", "x", "z/")
        self.assertEqual(self.all(), {"z/x/shed.md": "[[xx/a]]", "xx/a.md": "[[z/x/shed]]", "z/c.md": ""})

    def test_pins_move_along(self):
        self.write({"x/shed.md": "", "x/b.md": "", "xb.md": "", ".jot/pins.json": json.dumps(["x/b.md", "xb.md", "x/shed.md"])})
        self.cli("mv", "x/shed", "hut")
        self.cli("mv", "x", "y")
        self.assertEqual(self.cli("pins"), "y/b.md\nxb.md\nhut.md\n")

    def test_only_capitals(self):
        self.write({"shed.md": "", "a.md": "[[shed]] [s](shed.md)"})
        self.cli("mv", "shed", "Shed")
        self.assertEqual(self.cli("list"), "Shed.md\na.md\n")
        self.assertEqual(self.text("a.md"), "[[shed]] [s](Shed.md)")

    def test_refusals_change_nothing(self):
        self.write({"shed.md": "[[a]]", "a.md": "[[shed]]", "x/b.md": "", "y/b.md": ""})
        before = self.all()
        for old, new in (("shed", "a"), ("gone", "b"), ("shed", "../out"), ("shed", "x/../../out"), ("shed", "/tmp/jot-out"),
                         ("x", "x/y/z"), ("x", "x/"), ("x", "y"), ("x/b", "y/"), ("x", "../")):
            with self.subTest(old=old, new=new):
                self.cli("mv", old, new, code=1)
                self.assertEqual(self.all(), before)

    def test_dry_run(self):
        self.write({"x/shed.md": "[a](../a.md)", "a.md": "[[shed]]", "b.md": "[[a]]", "c.md": "[s](x/shed.md)", ".jot/pins.json": '["x/shed.md"]'})
        before = self.all()
        self.assertEqual(self.cli("mv", "x/shed", "new/deep/hut", "--dry-run"), "a.md\nc.md\nx/shed.md\n")
        self.assertEqual(self.all(), before)
        self.assertFalse((self.folder / "new").exists())
        self.cli("mv", "x/shed", "x/", "--dry-run", code=1)
