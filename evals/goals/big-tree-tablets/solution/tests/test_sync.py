import json
import shutil

from tests.case import TreeCase


class Sync(TreeCase):
    def setUp(self):
        super().setUp()
        self.cli("add", "lime", "Mill Lane", "--height", "12.5", "--girth", "180", "--note", "leans")
        self.cli("add", "oak", "Mill Lane", "--checked", "2026-01-01")
        self.cli("pack", self.tablet, "--name", "T1", "--street", "Mill Lane")

    def edit(self, number, **values):
        name = f"tree-{number:04d}.json"
        (self.tablet / name).write_text(json.dumps({**self.on_tablet(name), **values}))

    def sync(self, code=0):
        return self.cli("sync", self.tablet, code=code).strip()

    def test_both_directions(self):
        self.edit(1, height_cm=1314, note="leans a lot", gps=[1, 2])
        self.cli("set", 2, "girth", "90")
        self.cli("set", 2, "checked", "2026-03-01")
        self.edit(2, checked="2026-02-01", girth_cm=None)
        self.assertEqual(self.cli("sync", self.tablet, "--dry-run"), "T1: book 1, tablet 1, new 0, conflicts 0\n")
        self.assertEqual(self.sync(), "T1: book 1, tablet 1, new 0, conflicts 0")
        self.assertEqual(self.book()[1:], ["1;lime;Mill Lane;13,1;180;;;leans a lot", "2;oak;Mill Lane;;90;01.03.2026;;"])
        self.assertEqual((self.on_tablet()["height_cm"], self.on_tablet()["gps"]), (1314, [1, 2]))
        self.assertEqual(self.on_tablet("tree-0002.json")["girth_cm"], 90)
        self.assertEqual(self.sync(), "T1: book 0, tablet 0, new 0, conflicts 0")
        self.assertIn("10.03.2026  T1  height  12,5 -> 13,1", self.cli("history", 1))

    def test_conflicts(self):
        for side in ("book", "T1"):
            self.edit(1, girth_cm=190, note="split")
            self.cli("set", 1, "girth", "200")
            self.cli("set", 1, "note", "sick")
            self.assertEqual(self.sync(code=3), "T1: book 1, tablet 1, new 0, conflicts 1")
            self.assertEqual(self.on_tablet()["note"], "sick / split")
            self.assertEqual(self.cli("conflicts"), "1  girth  book 200  T1 190\n")
            self.cli("resolve", 1, "girth", side)
            self.cli("resolve", 1, "girth", side, code=1)
            self.sync()
            self.assertEqual(self.on_tablet()["girth_cm"], {"book": 200, "T1": 190}[side])
            self.assertIn({"book": ";200;", "T1": ";190;"}[side], self.book()[1])
            self.cli("set", 1, "girth", "180")
            self.sync()

    def test_new_and_felled_trees(self):
        copy = self.tablet.with_name("copy")
        (self.tablet / "new-x.json").write_text(json.dumps({"id": None, "key": "x9", "species": "elm", "street": "Mill Lane", "gps": 1}))
        shutil.copytree(self.tablet, copy)
        self.edit(1, felled="2026-03-02", girth_cm=185)
        self.cli("add", "fir", "mill lane")
        self.cli("fell", 2)
        self.assertEqual(self.sync(), "T1: book 1, tablet 3, new 1, conflicts 0")
        self.assertEqual(sorted(p.name for p in self.tablet.iterdir()), ["packed.json", "tree-0003.json", "tree-0004.json"])
        self.assertEqual(self.on_tablet("tree-0004.json")["gps"], 1)
        self.assertEqual(self.book()[1], "1;lime;Mill Lane;12,5;185;;02.03.2026;leans")
        self.assertEqual(self.cli("sync", copy), "T1: book 0, tablet 4, new 0, conflicts 0\n")
        self.assertEqual(len(self.book()), 5)

    def test_skipped_files(self):
        self.edit(1, girth_cm=5000, note="x")
        (self.tablet / "tree-0002.json").write_text("{")
        before = self.book()
        self.sync(code=3)
        self.assertEqual([line.split(":")[1] for line in self.err.splitlines()], [" tree-0001.json", " tree-0002.json"])
        self.assertEqual(self.book(), before)
        self.cli("sync", self.folder, code=1)

    def test_old_folder(self):
        (self.tablet / "packed.json").write_text('{"tablet": "T1", "streets": ["Mill Lane"]}')
        self.edit(1, girth_cm=190)
        self.edit(2, girth_cm=77)
        self.assertEqual(self.sync(code=3), "T1: book 1, tablet 0, new 0, conflicts 1")
        self.assertEqual(len(self.on_tablet("packed.json")["trees"]), 2)
