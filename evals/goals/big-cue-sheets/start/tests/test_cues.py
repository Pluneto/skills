from tests.case import CueCase

BOAT = ["CUES 1", "title: The Winter Boat", "", "# first act", "1  0:00  house 100", "2   1:30  house 0,front 80  # lights down",
        "2.5  1:45  spot 50", "9  12:10  out"]


class Cues(CueCase):
    def setUp(self):
        super().setUp()
        self.write(*BOAT)

    def test_check(self):
        self.assertEqual(self.cli("check", self.file), "")
        self.write("CUES 1", "1  0:00  house 101", "2  0:10  house", "3  0:20  a 1, a 2", "2  0:30  a 1", "4  0:10  a 1")
        self.assertEqual(self.cli("check", self.file, code=1).splitlines(), [f"{self.file}:{line}: {text}" for line, text in (
            (2, "not a level: 101"), (3, "not a change: house"), (4, "a is named twice"), (6, "the time goes back"))])

    def test_unknown_version(self):
        self.write("CUES 7", "whatever")
        self.assertEqual(self.cli("check", self.file, code=1), f"{self.file}:1: version 7 is not known\n")

    def test_lights_we_have(self):
        (self.folder / "lights.txt").write_text("house\nfront\n")
        self.assertEqual(self.cli("check", self.file, code=1), f"{self.file}:7: we have no light spot\n")

    def test_show(self):
        self.assertEqual(self.cli("show", self.file), "1  0:00  house 100\n2  1:30  house 0, front 80  lights down\n"
                                                      "2.5  1:45  spot 50\n9  12:10  out\n")

    def test_state(self):
        self.assertEqual(self.cli("state", self.file, "2.5"), "front 80\nspot 50\n")
        self.assertEqual(self.cli("state", self.file, "9"), "")
        self.cli("state", self.file, "3", code=1)

    def test_old_sheet(self):
        self.write("title: Old", "1 0:00 house 80%")
        self.assertEqual(self.cli("show", self.file), "1  0:00  house 80\n")

    def test_add_and_remove(self):
        self.cli("add", self.file, "2.2", "1:40", "side 5,front 0", "--note", "slow")
        self.assertEqual(self.lines(), [*BOAT[:6], "2.2  1:40  side 5, front 0  # slow", *BOAT[6:]])
        self.cli("remove", self.file, "2.2")
        self.assertEqual(self.lines(), BOAT)
        self.cli("add", self.file, "2.2", "1:20", "side 5", code=1)
        self.cli("add", self.file, "2", "1:20", "side 5", code=1)

    def test_retime(self):
        self.cli("retime", self.file, "+40", "--from", "2")
        self.assertEqual(self.lines()[5:], ["2   2:10  house 0,front 80  # lights down", "2.5  2:25  spot 50", "9  12:50  out"])
        self.cli("retime", self.file, "-1", code=1)

    def test_lights(self):
        self.cli("add", self.file, "3", "2:00", "front 20, spot 0")
        self.assertEqual(self.cli("lights", self.file), "front  2 cues  at most 80\nhouse  2 cues  at most 100\nspot  2 cues  at most 50\n")

    def test_compare(self):
        other = self.folder / "other.cue"
        other.write_text("\n".join([*BOAT[:4], "1  0:00  house 90", "2  1:31  house 0, front 80", "3  1:45  spot 1", BOAT[7]]) + "\n")
        self.assertEqual(self.cli("compare", self.file, self.file), "")
        self.assertEqual(self.cli("compare", self.file, other, code=1),
                         f"other lights: 1\nother time: 2\nonly in {self.file}: 2.5\nonly in {other}: 3\n")

    def test_sheet_with_problems_is_not_edited(self):
        self.write(*BOAT[:6], "2.5  1:45  spot 500")
        before = self.lines()
        self.assertEqual(self.cli("add", self.file, "7", "2:00", "spot 5", code=1), f"{self.file}:7: not a level: 500\n")
        self.assertEqual(self.lines(), before)

    def test_edit_that_makes_a_problem_is_refused(self):
        (self.folder / "lights.txt").write_text("house\nfront\nspot\n")
        self.cli("add", self.file, "7", "2:00", "sopt 5", code=1)
        self.assertIn("we have no light sopt", self.err)
        self.assertEqual(self.lines(), BOAT)

    def test_line_endings(self):
        self.write(*BOAT, ending="\r\n")
        self.cli("remove", self.file, "9")
        self.assertEqual(self.file.read_bytes().count(b"\r\n"), 7)


if __name__ == "__main__":
    import unittest
    unittest.main()
