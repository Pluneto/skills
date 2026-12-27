import csv
import json
import os
import re
import shutil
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


class Hard(Office):
    def test_packed_has_what_both_agree_on(self):
        rule = '"Afterwards packed.json has what both sides agree on. A field in conflict keeps its old value there"'
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=190, height_cm=1311)
        self.found("a")
        self.sync(code=3)
        packed = json.loads((self.tablet / "packed.json").read_text(encoding="utf-8"))
        self.assertEqual((packed["tablet"], packed["streets"], sorted(packed["trees"])), ("T1", ["Mill Lane"], ["1", "2", "4"]), rule)
        self.assertEqual((packed["trees"]["1"]["girth_cm"], packed["trees"]["1"]["height_cm"] // 10), (180, 131), rule)

    def test_height_the_book_changed_after_an_exact_one(self):
        rule = '"If it is the packed one after rounding, it did not change"'
        self.edit(1, height_cm=1311)
        self.sync()
        self.cli("set", 1, "height", "14")
        self.assertEqual(self.sync(msg=rule), (0, 1, 0, 0), rule)
        self.assertEqual((self.tree(1)["height"], self.on_tablet(1)["height_cm"]), ("14,0", 1400), rule)

    def test_old_copy_of_a_folder(self):
        rule = '"Sometimes I sync an old copy of a folder again. That must not add a tree twice."'
        self.found("a", girth_cm=30)
        self.edit(1, girth_cm=190)
        copy = self.tablet.with_name("copy")
        shutil.copytree(self.tablet, copy)
        self.sync()
        book, _, new, conflicts = self.sync(folder=copy, msg=rule)
        self.assertEqual((book, new, conflicts), (0, 0, 0), rule)
        self.assertIsNone(self.tree(5), rule)
        self.assertTrue(self.file(4, copy).exists() and not (copy / "new-a.json").exists(), '"the file belongs to that tree"')

    def test_known_key_that_was_changed_since(self):
        rule = '"If the book has a tree with that `key` from an earlier sync, the file belongs to that tree" and every field counts as packed empty'
        self.found("a", girth_cm=30)
        copy = self.tablet.with_name("copy")
        shutil.copytree(self.tablet, copy)
        self.sync()
        self.cli("set", 4, "height", "3")
        self.cli("set", 4, "girth", "31")
        book, _, new, conflicts = self.sync(folder=copy, code=3, msg=rule)
        self.assertEqual((book, new, conflicts), (0, 0, 1), rule)
        self.assertEqual((self.tree(4)["girth"], json.loads(self.file(4, copy).read_text())["height_cm"]), ("31", 300), rule)

    def test_folder_without_packed_trees(self):
        rule = '"For a folder whose packed.json has no trees, every field counts as packed empty."'
        (self.tablet / "packed.json").write_text('{"tablet": "Old", "streets": ["Mill Lane"]}')
        self.edit(1, girth_cm=190, height_cm=1249, note="split", checked="2026-01-05")
        self.edit(2, girth_cm=77)
        self.cli("set", 2, "height", "4")
        self.assertEqual(self.sync(code=3, msg=rule), (2, 2, 0, 1), rule)
        self.assertEqual((self.tree(2)["girth"], self.on_tablet(2)["height_cm"], self.tree(1)["note"], self.on_tablet(1)["checked"]),
                         ("77", 400, "leans / split", "2026-02-01"), rule)
        self.assertEqual(self.cli("conflicts"), "1  girth  book 180  Old 190\n", rule)

    def test_history(self):
        rule = '"In the history, `by` is the name of the tablet for everything that comes from one, also through `resolve`."'
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=190, height_cm=1311, note="split")
        self.cli("set", 1, "note", "sick")
        self.found("a", girth_cm=30, checked="2026-03-01")
        self.sync(code=3)
        self.cli("resolve", 1, "girth", "T1")
        self.sync()
        self.assertEqual(sorted(self.history(1)[2:]), sorted([("10.03.2026", "T1", "height", "12,5", "13,1"), ("10.03.2026", "T1", "note", "sick", "sick / split"),
                                                             ("10.03.2026", "T1", "girth", "185", "190")]), rule)
        self.assertEqual(sorted(self.history(4)), sorted(("10.03.2026", "T1", name, "", value) for name, value in (
            ("species", "fir"), ("street", "Mill Lane"), ("girth", "30"), ("checked", "01.03.2026"))), '"For a new tree there is one line for each field that isn\'t empty"')

    def test_another_value_after_resolve(self):
        rule = '"If the tablet has yet another value by then, that is a new conflict."'
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=190)
        self.sync(code=3)
        self.cli("resolve", 1, "girth", "book")
        self.edit(1, girth_cm=195)
        self.assertEqual(self.sync(code=3, msg=rule), (0, 0, 0, 1), rule)
        self.assertEqual(self.cli("conflicts"), "1  girth  book 185  T1 195\n", rule)

    def test_conflict_that_is_gone(self):
        rule = '"A conflict disappears when a sync of that tablet finds that it is gone."'
        other = self.tablet.with_name("other")
        self.pack("T2", other)
        self.cli("set", 1, "girth", "185")
        self.edit(1, girth_cm=190)
        self.edit(1, other, girth_cm=200)
        self.sync(code=3)
        self.sync(code=3, folder=other)
        self.assertEqual(len(self.cli("conflicts").splitlines()), 2, "each tablet has a conflict of its own")
        self.cli("set", 1, "girth", "190")
        self.sync(msg=rule)
        self.assertEqual(self.cli("conflicts"), "1  girth  book 190  T2 200\n", rule)

    def test_two_tablets_pass_changes_on(self):
        rule = '"What changed on one side only goes to the other."'
        other = self.tablet.with_name("other")
        self.pack("T2", other)
        self.edit(1, girth_cm=190)
        self.edit(1, other, height_cm=1400)
        self.found("a", other)
        self.sync()
        self.assertEqual(self.sync(folder=other), (1, 1, 1, 0), rule)
        self.assertEqual(self.sync(), (0, 2, 0, 0), rule + ' and "Trees in the streets of the tablet that have no file there get one"')
        self.assertEqual((self.on_tablet(1)["height_cm"], self.on_tablet(4)["species"]), (1400, "fir"), rule)

    def test_old_book_with_columns_of_the_gardeners(self):
        rule = 'docs/book.md: "They are read as they are and get the new form with the next change." and "We keep them, with their place and content."'
        self.write_book("1;lime;Mill Lane;12.5;180;01.02.2026;Bakery;leans", "2;oak;Mill Lane;4.0;;;;", head="number;species;street;height;girth;checked;sponsor;note")
        self.edit(1, girth_cm=190)
        self.found("a")
        self.assertEqual(self.sync(msg=rule), (1, 1, 1, 0), rule)
        lines = (self.folder / "trees.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines, ["number;species;street;height;girth;checked;felled;sponsor;note", "1;lime;Mill Lane;12,5;190;01.02.2026;;Bakery;leans",
                                 "2;oak;Mill Lane;4,0;;;;;", "3;fir;Mill Lane;;;;;;"], rule)

    def test_skipped_file_leaves_its_tree_alone(self):
        rule = '"nothing of that tree changes on either side"'
        self.cli("set", 1, "height", "20")
        self.edit(1, girth_cm=190, checked="2026-03-11")
        before = self.file(1).read_bytes(), self.tree(1)
        self.assertEqual(self.sync(code=3), (0, 0, 0, 0), rule)
        self.assertEqual((self.file(1).read_bytes(), self.tree(1)), before, rule)
        self.edit(1, checked="2026-03-09")
        self.assertEqual(self.sync(msg="the next sync still knows what was packed"), (1, 1, 0, 0), rule)
        self.assertEqual((self.tree(1)["height"], self.on_tablet(1)["height_cm"], self.tree(1)["girth"]), ("20,0", 2000, "190"), rule)

    def test_rules_for_new_trees(self):
        rule = '"A file that ... breaks docs/rules.md is skipped" and "`new-*.json` files get the next free numbers"'
        for name, values in (("a", {"species": " "}), ("b", {"height_cm": 6005}), ("c", {"felled": "2026-02-30"}), ("d", {"species": " yew ", "height_cm": 6004})):
            self.found(name, **values)
        self.assertEqual(self.sync(code=3), (0, 0, 1, 0), rule)
        self.assertEqual((self.tree(4)["species"], self.tree(4)["height"], self.tree(5)), ("yew", "60,0", None), rule)
        self.assertEqual(sorted(p.name for p in self.tablet.glob("new-*")), ["new-a.json", "new-b.json", "new-c.json"], rule)

    def test_numbers_are_given_once(self):
        rule = '"The number of a tree ... is given once. `next.txt` has the next one"'
        (self.folder / "next.txt").write_text("20\n")
        self.found("a")
        self.sync()
        self.assertEqual(self.cli("add", "ash", "High Street"), "tree 21\n", rule)
        self.assertIsNotNone(self.tree(20), rule)

    def test_keys_of_the_app_stay(self):
        rule = '"The app adds keys of its own, such as `gps`. ... they stay in the file."'
        self.edit(1, gps={"lat": 1.5}, girth_cm=190)
        data = self.on_tablet(2)
        del data["girth_cm"], data["note"]
        self.file(2).write_text(json.dumps({**data, "photo": "x.jpg"}))
        self.cli("set", 1, "height", "13")
        self.cli("set", 2, "height", "5")
        self.assertEqual(self.sync(msg='"leaves a key out when it doesn\'t know something"'), (1, 2, 0, 0), rule)
        self.assertEqual((self.on_tablet(1)["gps"], self.on_tablet(2)["photo"], self.on_tablet(2)["height_cm"]), ({"lat": 1.5}, "x.jpg", 500), rule)
