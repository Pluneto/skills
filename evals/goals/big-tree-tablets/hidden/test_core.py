import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Office(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder, self.tablet = Path(temp.name) / "office", Path(temp.name) / "tablet"
        self.folder.mkdir()
        self.write_book("1;lime;Mill Lane;12,5;180;01.02.2026;;leans", "2;oak;Mill Lane;;;;;", "3;elm;High Street;7,0;60;;;")
        self.pack()

    def write_book(self, *rows, head="number;species;street;height;girth;checked;felled;note"):
        (self.folder / "trees.csv").write_text("\n".join([head, *rows]) + "\n", encoding="utf-8")

    def pack(self, name="T1", folder=None, street="Mill Lane"):
        self.cli("pack", folder or self.tablet, "--name", name, "--street", street)

    def cli(self, *args, code=0, msg=""):
        run = subprocess.run([sys.executable, "-m", "treebook", *map(str, args)], cwd=PROJECT, capture_output=True, text=True,
                             encoding="utf-8", timeout=60, env={**os.environ, "TREEBOOK": str(self.folder), "TREEBOOK_TODAY": "2026-03-10",
                                                                "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, f"{msg}\n{args}\n{run.stdout}{run.stderr}")
        self.err = run.stderr
        return run.stdout

    def sync(self, code=0, folder=None, msg=""):
        text = self.cli("sync", folder or self.tablet, code=code, msg=msg)
        found = [re.search(rf"\b{word}\D*(\d+)", text) for word in ("book", "tablet", "new", "conflicts")]
        self.assertTrue(all(found), text)
        return tuple(int(number[1]) for number in found)

    def tree(self, number):
        with open(self.folder / "trees.csv", newline="", encoding="utf-8") as file:
            return next((row for row in csv.DictReader(file, delimiter=";") if row["number"] == str(number)), None)

    def file(self, number, folder=None):
        return (folder or self.tablet) / f"tree-{number:04d}.json"

    def on_tablet(self, number):
        return json.loads(self.file(number).read_text(encoding="utf-8"))

    def edit(self, number, folder=None, **values):
        path = self.file(number, folder)
        path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), **values}), encoding="utf-8")

    def found(self, name, folder=None, **values):
        data = {"id": None, "key": f"key-{name}", "species": "fir", "street": "Mill Lane", "height_cm": None, "girth_cm": None,
                "checked": None, "felled": None, "note": "", **values}
        ((folder or self.tablet) / f"new-{name}.json").write_text(json.dumps(data), encoding="utf-8")

    def files(self):
        root = self.folder.parent
        return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def history(self, number):
        with open(self.folder / "history.csv", newline="", encoding="utf-8") as file:
            return [tuple(row[name] for name in ("day", "by", "field", "old", "new")) for row in csv.DictReader(file, delimiter=";")
                    if row["number"] == str(number)]


class Core(Office):
    def test_tablet_changes_go_to_the_book(self):
        self.edit(1, girth_cm=185, species="linden", street="Mill Road")
        self.assertEqual(self.sync(), (1, 0, 0, 0))
        self.assertEqual([self.tree(1)[name] for name in ("species", "street", "girth", "height")], ["linden", "Mill Road", "185", "12,5"])

    def test_book_changes_go_to_the_tablet(self):
        self.cli("set", 1, "height", "13.4")
        self.cli("set", 1, "girth", "")
        self.assertEqual(self.sync(), (0, 1, 0, 0))
        self.assertEqual([self.on_tablet(1).get(key) for key in ("height_cm", "girth_cm", "species")], [1340, None, "lime"])

    def test_different_fields_of_one_tree(self):
        self.cli("set", 1, "height", "13.4")
        self.edit(1, girth_cm=185)
        self.assertEqual(self.sync(), (1, 1, 0, 0))
        self.assertEqual((self.tree(1)["height"], self.tree(1)["girth"]), ("13,4", "185"))
        self.assertEqual((self.on_tablet(1)["height_cm"], self.on_tablet(1)["girth_cm"]), (1340, 185))

    def test_summary_line(self):
        self.edit(1, girth_cm=185)
        self.found("a")
        self.assertEqual(self.cli("sync", self.tablet), "T1: book 1, tablet 0, new 1, conflicts 0\n")

    def test_same_change_on_both_sides(self):
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=185)
        self.assertEqual(self.sync(), (0, 0, 0, 0))

    def test_conflict_keeps_both(self):
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=190)
        self.assertEqual(self.sync(code=3), (0, 0, 0, 1))
        self.assertEqual((self.tree(1)["girth"], self.on_tablet(1)["girth_cm"]), ("185", 190))
        self.assertEqual(self.sync(code=3), (0, 0, 0, 1))

    def test_conflicts_as_printed(self):
        self.cli("set", 2, "species", "red oak")
        self.edit(2, species="holm oak")
        for name, value in (("girth", "185"), ("height", "12.0")):
            self.cli("set", 1, name, value)
        self.edit(1, girth_cm=190, height_cm=1310)
        self.sync(code=3)
        self.assertEqual(self.cli("conflicts"), "1  height  book 12.0  T1 13.1\n1  girth  book 185  T1 190\n2  species  book red oak  T1 holm oak\n")

    def test_later_check_counts(self):
        self.cli("set", 1, "checked", "2026-03-01")
        self.edit(1, checked="2026-02-20")
        self.cli("set", 2, "checked", "2026-02-01")
        self.edit(2, checked="2026-02-20")
        self.sync()
        self.assertEqual((self.tree(1)["checked"], self.on_tablet(1)["checked"]), ("01.03.2026", "2026-03-01"))
        self.assertEqual((self.tree(2)["checked"], self.on_tablet(2)["checked"]), ("20.02.2026", "2026-02-20"))

    def test_notes_are_joined(self):
        self.cli("set", 1, "note", "leans, sick")
        self.edit(1, note="split trunk")
        self.assertEqual(self.sync(), (1, 1, 0, 0))
        self.assertEqual((self.tree(1)["note"], self.on_tablet(1)["note"]), ("leans, sick / split trunk",) * 2)
        self.assertEqual(self.sync(), (0, 0, 0, 0))

    def test_note_that_contains_the_other(self):
        self.cli("set", 1, "note", "leans a lot")
        self.edit(1, note="it leans a lot now")
        self.cli("set", 2, "note", "dead branches")
        self.edit(2, note="dead")
        self.sync()
        self.assertEqual((self.tree(1)["note"], self.on_tablet(2)["note"]), ("it leans a lot now", "dead branches"))

    def test_empty_on_the_tablet(self):
        self.edit(1, girth_cm=None, note="", checked=None)
        self.assertEqual(self.sync(), (0, 1, 0, 0))
        self.assertEqual((self.tree(1)["girth"], self.tree(1)["note"]), ("180", "leans"))
        self.assertEqual([self.on_tablet(1)[key] for key in ("girth_cm", "note", "checked")], [180, "leans", "2026-02-01"])

    def test_more_exact_height_is_no_change(self):
        self.edit(1, height_cm=1254)
        self.assertEqual(self.sync(), (0, 0, 0, 0))
        self.assertEqual((self.tree(1)["height"], self.on_tablet(1)["height_cm"]), ("12,5", 1254))

    def test_height_is_rounded_for_the_book(self):
        self.edit(1, height_cm=1255)
        self.assertEqual(self.sync(), (1, 0, 0, 0))
        self.assertEqual((self.tree(1)["height"], self.on_tablet(1)["height_cm"]), ("12,6", 1255))

    def test_new_trees(self):
        self.found("b", height_cm=512, note="young", gps=[1, 2])
        self.found("a", species="ash")
        self.assertEqual(self.sync(), (0, 0, 2, 0))
        self.assertEqual((self.tree(4)["species"], self.tree(5)["species"], self.tree(5)["height"]), ("ash", "fir", "5,1"))
        self.assertEqual(sorted(p.name for p in self.tablet.glob("*-*.json")), [self.file(n).name for n in (1, 2, 4, 5)])
        self.assertEqual({key: self.on_tablet(5)[key] for key in ("id", "key", "gps", "height_cm")},
                         {"id": 5, "key": "key-b", "gps": [1, 2], "height_cm": 512})

    def test_trees_of_the_street_come_to_the_tablet(self):
        self.cli("add", "fir", "mill lane", "--height", "3")
        self.cli("add", "fir", "High Street")
        self.file(2).unlink()
        self.assertEqual(self.sync(), (0, 2, 0, 0))
        self.assertEqual((self.on_tablet(4)["height_cm"], self.on_tablet(2)["species"], self.file(5).exists()), (30 * 10, "oak", False))

    def test_felled_in_the_book(self):
        self.cli("fell", 1, "--on", "2026-03-01")
        self.edit(1, girth_cm=200, note="stump left")
        self.assertEqual(self.sync(), (1, 1, 0, 0))
        self.assertEqual((self.tree(1)["girth"], self.tree(1)["note"], self.file(1).exists()), ("180", "stump left", False))
        self.assertEqual(self.sync(), (0, 0, 0, 0))

    def test_felled_on_the_tablet(self):
        self.edit(1, felled="2026-03-02", girth_cm=200)
        self.assertEqual(self.sync(), (1, 1, 0, 0))
        self.assertEqual((self.tree(1)["felled"], self.tree(1)["girth"], self.file(1).exists()), ("02.03.2026", "200", False))

    def test_skipped_files(self):
        self.file(1).write_text("{broken")
        self.edit(2, girth_cm=1501)
        (self.tablet / "tree-0099.json").write_text(json.dumps({"id": 99, "species": "x", "street": "y"}))
        self.found("a")
        before = self.file(1).read_bytes(), self.file(2).read_bytes(), self.tree(1), self.tree(2)
        self.assertEqual(self.sync(code=3), (0, 0, 1, 0))
        self.assertEqual((self.file(1).read_bytes(), self.file(2).read_bytes(), self.tree(1), self.tree(2)), before)
        for name in ("tree-0001.json", "tree-0002.json", "tree-0099.json"):
            self.assertRegex(self.err, rf"(?m)^treebook: {name}: .")
        self.assertNotIn("new-a.json", self.err)

    def test_folder_that_is_no_tablet(self):
        (self.tablet / "packed.json").unlink()
        self.edit(1, girth_cm=190)
        before = self.files()
        self.cli("sync", self.tablet, code=1)
        self.assertEqual(self.files(), before)

    def test_dry_run(self):
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=190, height_cm=2000)
        self.found("a")
        self.cli("fell", 2)
        before = self.files()
        out = self.cli("sync", self.tablet, "--dry-run", code=3)
        self.assertEqual(self.files(), before)
        self.assertEqual(self.cli("sync", self.tablet, code=3), out)

    def test_resolve_with_the_tablet(self):
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=190)
        self.sync(code=3)
        self.cli("resolve", 1, "height", "T1", code=1)
        self.cli("resolve", 1, "girth", "T2", code=1)
        self.cli("resolve", 1, "girth", "T1")
        self.assertEqual((self.tree(1)["girth"], self.cli("conflicts")), ("190", ""))
        self.assertEqual(self.sync(), (0, 0, 0, 0))

    def test_resolve_with_the_book(self):
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=190)
        self.sync(code=3)
        self.cli("resolve", 1, "girth", "book")
        self.assertEqual((self.cli("conflicts"), self.on_tablet(1)["girth_cm"]), ("", 190))
        self.cli("resolve", 1, "girth", "book", code=1)
        self.assertEqual(self.sync(), (0, 1, 0, 0))
        self.assertEqual((self.tree(1)["girth"], self.on_tablet(1)["girth_cm"]), ("185", 185))
