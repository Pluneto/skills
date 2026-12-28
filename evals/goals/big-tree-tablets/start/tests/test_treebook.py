from tests.case import ROOT, TreeCase


class Treebook(TreeCase):
    def setUp(self):
        super().setUp()
        self.cli("add", "lime", "Mill Lane", "--height", "12.5", "--girth", "180", "--note", "near the bridge; leans")
        self.cli("add", "oak", "High Street")

    def test_book(self):
        self.assertEqual(self.book(), ["number;species;street;height;girth;checked;felled;note",
                                       '1;lime;Mill Lane;12,5;180;;;"near the bridge; leans"', "2;oak;High Street;;;;;"])
        self.assertEqual(self.cli("list"), "1  lime  Mill Lane  12.5\n2  oak  High Street\n")

    def test_set_and_history(self):
        self.cli("set", 1, "height", "13")
        self.cli("set", 1, "height", "13,0")
        self.cli("set", 1, "checked", "2026-03-02")
        self.assertEqual(self.cli("history", 1).splitlines()[-2:],
                         ["10.03.2026  office  height  12,5 -> 13,0", "10.03.2026  office  checked   -> 02.03.2026"])
        self.assertEqual(len(self.cli("history", 1).splitlines()), 7)

    def test_rules(self):
        for field, value in (("height", "60.1"), ("height", "0"), ("height", "1.25"), ("girth", "1501"), ("checked", "2026-03-11"),
                             ("checked", "2026-02-30"), ("species", " ")):
            self.cli("set", 1, field, value, code=1)

    def test_felled(self):
        self.cli("fell", 1, "--on", "2026-03-01")
        self.cli("set", 1, "girth", "190", code=1)
        self.cli("set", 1, "note", "gone")
        self.assertEqual(self.cli("list", "--street", "mill lane"), "1  lime  Mill Lane  12.5  felled 2026-03-01\n")

    def test_due_and_streets(self):
        self.cli("add", "elm", "mill lane", "--height", "7", "--checked", "2024-05-01")
        self.cli("set", 1, "checked", "2026-01-01")
        self.assertEqual(self.cli("due", "--before", "2025-01-01"), "2  oak  High Street  never checked\n3  elm  mill lane  2024-05-01\n")
        self.cli("fell", 1)
        self.assertEqual(self.cli("streets"), "High Street  1\nmill lane  1  highest 7.0\n")

    def test_sample(self):
        sample = ROOT / "sample" / "trees.csv"
        (self.folder / "trees.csv").write_bytes(sample.read_bytes())
        self.assertEqual(len(self.cli("list").splitlines()), 80)
        self.cli("set", 3, "note", "seen")
        self.assertEqual(self.book()[0], "number;species;street;height;girth;checked;felled;sponsor;note")
        self.assertEqual(len(self.book()), 81)

    def test_old_book(self):
        (self.folder / "trees.csv").write_text("number;species;street;height;girth;checked;sponsor;note\n"
                                               "7;lime;Mill Lane;12.5;180;02.03.2020;Bakery;x\n")
        (self.folder / "next.txt").unlink()
        self.cli("set", 7, "girth", "181")
        self.assertEqual(self.cli("add", "elm", "Mill Lane"), "tree 8\n")
        self.assertEqual(self.book(), ["number;species;street;height;girth;checked;felled;sponsor;note",
                                       "7;lime;Mill Lane;12,5;181;02.03.2020;;Bakery;x", "8;elm;Mill Lane;;;;;;"])

    def test_pack(self):
        self.cli("add", "elm", "mill lane")
        self.cli("fell", 3)
        self.assertEqual(self.cli("pack", self.tablet, "--name", "T1", "--street", "Mill Lane"), "1 trees packed\n")
        self.assertEqual(sorted(p.name for p in self.tablet.iterdir()), ["packed.json", "tree-0001.json"])
        tree = self.on_tablet()
        self.assertEqual((tree["id"], tree["height_cm"], tree["checked"]), (1, 1250, None))
        self.assertEqual(self.on_tablet("packed.json")["trees"], {"1": {k: v for k, v in tree.items() if k != "id"}})
        self.cli("pack", self.tablet, "--name", "T1", "--street", "Mill Lane", code=1)


if __name__ == "__main__":
    import unittest
    unittest.main()
