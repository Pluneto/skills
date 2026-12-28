from tests.case import CueCase

BOAT = ["CUES 2", "title: The Winter Boat", "group wash = front, side-left", "", "# first act", "cue 1 at 0:00 fade 0", "  house 100",
        "  wash 50", 'cue 2 at 1:30 "lights down"', "  house 0", "  # slowly", "  wash +20", "  front 90", "cue 2.5 after 4.5 fade 3.5", "  out"]


class Version2(CueCase):
    def setUp(self):
        super().setUp()
        self.write(*BOAT)

    def test_show_and_state(self):
        self.assertEqual(self.cli("show", self.file), "1  0:00  fade 0  house 100, wash 50\n"
                         "2  1:30  house 0, wash +20, front 90  lights down\n2.5  1:34.5  fade 3.5  out\n")
        self.assertEqual(self.cli("state", self.file, 2), "front 90\nside-left 70\n")

    def test_problems(self):
        self.write("CUES 2", "group a = b, a", "cue 1 after 3", "  a 1", "cue 2 at 0:10", "cue 3 at 0:20 fade 601", "  c 1", "group d = e")
        out = self.cli("check", self.file, code=1).splitlines()
        self.assertEqual([line.removeprefix(f"{self.file}:").split(":")[0] for line in out], ["2", "3", "4", "5", "6", "7", "8"])

    def test_edits(self):
        self.cli("add", self.file, "2.2", "wash -10", "--after", "1.5", "--note", 'a "b"')
        self.assertEqual(self.lines()[13:], ["cue 2.2 after 1.5 \"a 'b'\"", "  wash -10", "cue 2.5 at 1:34.5 fade 3.5", "  out"])
        self.cli("retime", self.file, "+10", "--from", "2.2")
        self.assertEqual(self.lines()[13:16:2], ["cue 2.2 at 1:41.5 \"a 'b'\"", "cue 2.5 at 1:44.5 fade 3.5"])
        self.cli("remove", self.file, "2")
        self.assertEqual(self.lines()[8], "  # slowly")

    def test_convert_to_1(self):
        out = self.cli("convert", self.file, "--to", 1, code=1)
        self.assertEqual([line.split(":", 1)[1] for line in out.splitlines()],
                         ["6: fade is lost", "14: fade is lost", "14: part of a second is lost"])
        self.assertEqual(self.lines(), BOAT)
        self.cli("convert", self.file, "--to", 1, "--lossy")
        self.assertEqual(self.lines(), ["CUES 1", "title: The Winter Boat", "", "# first act", "1  0:00  house 100, front 50, side-left 50",
                                        "2  1:30  house 0, front 90, side-left 70  # lights down", "# slowly", "2.5  1:34  out"])
        self.assertEqual((self.folder / "boat.cue.v2").read_text().splitlines(), BOAT)

    def test_there_and_back(self):
        old = ["CUES 1", "title: X", "", "1  0:00  house 100  # go", "# later", "2.5  1:00  out"]
        self.write(*old, ending="\r\n")
        before = self.file.read_bytes()
        self.cli("convert", self.file, "--to", 2)
        self.assertEqual(self.file.read_text().splitlines(), ["CUES 2", "title: X", "", 'cue 1 at 0:00 "go"', "  house 100", "# later", "cue 2.5 at 1:00", "  out"])
        self.assertEqual(self.cli("convert", self.file, "--to", 2), "already version 2\n")
        self.cli("convert", self.file, "--to", 1, "-o", self.folder / "back.cue")
        self.assertEqual((self.folder / "back.cue").read_bytes(), before)
        self.cli("convert", self.file, "--to", 1, "-o", self.folder / "back.cue", code=1)
