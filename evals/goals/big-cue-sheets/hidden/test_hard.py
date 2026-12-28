import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
BOAT = ["CUES 2", "title: The Winter Boat", "group wash = front, side-left", "", "# first act", "cue 1 at 0:00 fade 0", "  house 100",
        "  wash 50", "cue 2 at 1:30 \"lights down\"", "  house 0", "  wash +20", "  front 90", "cue 2.5 after 4.5 fade 3.5", "  out"]
OLD = ["CUES 1", "title: The Winter Boat", "", "# first act", "1  0:00  house 100", "2  1:30  house 0, front 80  # lights down",
       "", "2.5  1:45  spot 50", "# the end", "9  12:10  out"]


class Sheets(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "boat.cue"

    def write(self, *lines, name="boat.cue", ending="\n"):
        path = self.folder / name
        path.write_bytes("".join(line + ending for line in lines).encode())
        return path

    def lines(self, name="boat.cue"):
        return (self.folder / name).read_bytes().decode().splitlines()

    def tidy(self, name="boat.cue"):
        return ["  " + line.lstrip() if line[:1].isspace() and line.strip() else line for line in self.lines(name)]

    def files(self):
        return {p.name: p.read_bytes() for p in self.folder.iterdir()}

    def cli(self, *args, code=0, msg=""):
        run = subprocess.run([sys.executable, "-m", "cues", *map(str, args)], cwd=PROJECT, capture_output=True, text=True,
                             encoding="utf-8", timeout=60, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, f"{msg}\n{args}\n{run.stdout}{run.stderr}")
        self.err = run.stderr
        return run.stdout

    def problem_lines(self, *lines):
        self.write(*lines)
        out = self.cli("check", self.file, code=1)
        return sorted({int(line.removeprefix(f"{self.file}:").split(":")[0]) for line in out.splitlines()})

    def state(self, number, name="boat.cue", msg=""):
        return dict(line.split() for line in self.cli("state", self.folder / name, number, msg=msg).splitlines())

    def times(self, name="boat.cue"):
        return [line.split()[1] for line in self.cli("show", self.folder / name).splitlines()]


class Hard(Sheets):
    def test_there_and_back_is_the_same(self):
        rule = '"A version 1 sheet in our usual spelling is the same after going to version 2 and back, byte for byte."'
        for ending in ("\n", "\r\n"):
            self.write(*OLD, "9.5  12:10  a 0, b 100  # it's 50% # really", "", ending=ending)
            before = self.file.read_bytes()
            self.cli("convert", self.file, "--to", 2, "-o", self.folder / f"two{len(ending)}.cue")
            self.assertEqual(self.files()[f"two{len(ending)}.cue"].count(b"\r"), 0 if ending == "\n" else len(self.lines(f"two{len(ending)}.cue")),
                             '"A sheet keeps its line endings, Windows or Unix"')
            self.cli("convert", self.folder / f"two{len(ending)}.cue", "--to", 1, "-o", self.folder / f"back{len(ending)}.cue")
            self.assertEqual(self.files()[f"back{len(ending)}.cue"], before, rule)

    def test_old_sheet_without_first_line(self):
        rule = 'docs/format-1.md: "Sheets from before 2022 start without it" and "write `80%`"'
        self.write("title: Old", "1 0:00 house 80%, front 5%", "2 0:10   out   #   dark")
        self.cli("convert", self.file, "--to", 2, msg=rule)
        self.assertEqual(self.tidy(), ["CUES 2", "title: Old", "cue 1 at 0:00", "  house 80", "  front 5", 'cue 2 at 0:10 "dark"', "  out"], rule)

    def test_usual_fade_of_the_desk_is_no_loss(self):
        rule = '"Our desk takes 2 seconds to go from one cue to the next" and "a fade that isn\'t the usual one of our desk"'
        self.write("CUES 2", "cue 1 at 0:00 fade 2", "  a 1", "cue 2 after 1.5 fade 2.0", "  a 2", "cue 3 after 0.5", "  a 3")
        out = self.cli("convert", self.file, "--to", 1, code=1)
        self.assertEqual(out, f"{self.file}:4: part of a second is lost\n", rule)
        self.write("CUES 2", "cue 1 at 0:00 fade 2", "  a 1", "cue 2 after 1 fade 2.0", "  a 2")
        self.cli("convert", self.file, "--to", 1, msg=rule)

    def test_quotes_in_notes(self):
        rule = '"Notes stay notes, but `"` in a note becomes `\'` in version 2."'
        self.write("CUES 1", '1  0:00  a 1  # "now" she says')
        self.cli("add", self.file, "2", "0:10", "a 2", "--note", 'the "old" way')
        self.cli("convert", self.file, "--to", 2, msg=rule)
        self.assertEqual([line for line in self.lines() if line.startswith("cue")],
                         ["cue 1 at 0:00 \"'now' she says\"", "cue 2 at 0:10 \"the 'old' way\""], rule)

    def test_comments_inside_a_cue(self):
        self.write("CUES 2", "cue 1 at 0:00", "  a 1", "  # slowly", "", "  b 2", "    # on the left", "cue 2 at 0:10", "  a 5")
        self.assertEqual(self.state(1), {"a": "1", "b": "2"}, '"Comments have their own lines, indented or not."')
        self.cli("convert", self.file, "--to", 1, "-o", self.folder / "one.cue")
        lines = self.lines("one.cue")
        self.assertEqual([line.strip() for line in lines if line.strip().startswith("#")], ["# slowly", "# on the left"],
                         '"Title, comments and empty lines keep their places among the cues."')
        self.assertEqual((lines.count(""), lines[-1]), (1, "2  0:10  a 5"), '"keep their places among the cues"')
        self.assertEqual(self.cli("check", self.folder / "one.cue"), "", '"A command never leaves a sheet with problems behind."')

    def test_add_in_front_of_a_following_cue(self):
        rule = '"or `add` puts one in between, the `after` cue gets `at` with the time it had"'
        self.write(*BOAT)
        self.cli("add", self.file, "2.2", "spot 50", "--after", "1")
        self.assertEqual(self.tidy(), [*BOAT[:12], "cue 2.2 after 1", "  spot 50", "cue 2.5 at 1:34.5 fade 3.5", "  out"], rule)
        self.cli("add", self.file, "2.3", "spot 60", "--after", "8", code=1, msg='"A command never leaves a sheet with problems behind."')
        self.assertEqual(self.times(), ["0:00", "1:30", "1:31", "1:34.5"], rule)

    def test_removing_the_first_cue(self):
        rule = '"When `remove` takes away the cue before an `after` cue ... the `after` cue gets `at` with the time it had."'
        self.write("CUES 2", "cue 1 at 0:05", "  a 50", "  # kept", "cue 2 after 3", "  a +10", "cue 3 after 2", "  b 1")
        self.cli("remove", self.file, "1", msg=rule)
        self.assertEqual(self.lines(), ["CUES 2", "  # kept", "cue 2 at 0:08", "  a +10", "cue 3 after 2", "  b 1"],
                         rule + ' and "Comments, empty lines, spacing and order stay as they are."')

    def test_edits_leave_the_spelling_of_others_alone(self):
        rule = '"A command changes only the lines it has to change. ... spacing and order stay as they are."'
        odd = ["CUES 2", "group g = a, b", "cue  1  at  0:10   fade 2.0", "\tg   +5", 'cue 2   after 1.0  "x"', "   a 1"]
        self.write(*odd, ending="\r\n")
        self.file.chmod(0o600)
        self.cli("add", self.file, "3", "0:30", "g 7")
        lines = self.lines()
        self.assertEqual((lines[:-1], lines[-1].split()), ([*odd, "cue 3 at 0:30"], ["g", "7"]), rule)
        self.cli("retime", self.file, "-10")
        lines = self.lines()
        self.assertEqual([line for place, line in enumerate(lines) if place not in (2, 6)], [*odd[:2], *odd[3:], lines[-1]], rule)
        self.assertEqual((lines[2].split(), lines[6].split()), (["cue", "1", "at", "0:00", "fade", "2.0"], ["cue", "3", "at", "0:20"]), rule)
        self.assertEqual((self.file.stat().st_mode & 0o777, self.file.read_bytes().count(b"\r\n")), (0o600, 8), '"keeps its line endings ... and its permissions"')

    def test_lights_we_have(self):
        rule = 'docs/format-1.md: "Any other name in a sheet is a problem then."'
        (self.folder / "lights.txt").write_text("front\nhouse\n")
        found = self.problem_lines("CUES 2", "group g = front, moon", "cue 1 at 0:00", "  g 5", "  house 5", "  sun 5")
        self.assertEqual([line for line in found if line != 4], [2, 6], rule)
        self.write("CUES 2", "group g = front", "cue 1 at 0:00", "  g 5", "  house 5")
        self.cli("check", self.file, msg=rule)

    def test_name_of_a_group_and_of_a_light(self):
        rule = '"A group can\'t have the name of another group or of a light its sheet uses."'
        self.write("CUES 2", "group g = a, h", "group h = b", "cue 1 at 0:00", "  a 5")
        self.cli("check", self.file, code=1, msg=rule)
        self.write("CUES 2", "group g = a, h", "group k = b", "cue 1 at 0:00", "  a 5", "  h 5")
        self.cli("check", self.file, msg=rule)

    def test_out_stands_alone_in_version_2(self):
        self.assertTrue(self.problem_lines("CUES 2", "cue 1 at 0:00", "  a 5", "  out"), '"`out` alone turns everything off" and "Everything else is as in version 1."')
        self.write("CUES 2", "group g = a, b", "cue 1 at 0:00", "  g 50", "cue 2 at 0:10", "  out", "cue 3 at 0:20", "  a +5")
        self.assertEqual(self.state(3), {"a": "5"}, '"that much more or less than before the cue"')

    def test_lights_and_compare_know_version_2(self):
        rule = '"All commands work with both versions."'
        self.write(*BOAT[:12], "cue 3 at 2:00", "  wash +10", "cue 4 at 3:00", "  wash -70")
        found = {line.split()[0]: line.split()[-1] for line in self.cli("lights", self.file, msg=rule).splitlines()}
        self.assertEqual(found, {"front": "100", "house": "100", "side-left": "80"}, rule)
        self.write("CUES 1", "1  0:00  house 100, front 50, side-left 50", "2  1:30  house 0, front 90, side-left 70",
                   "3  2:00  front 100, side-left 80", "4  3:00  front 31, side-left 10", name="one.cue")
        self.assertEqual(self.cli("compare", self.file, self.folder / "one.cue", code=1, msg=rule), "other lights: 4\n", rule)

    def test_sheet_with_problems_is_not_converted(self):
        rule = '"A sheet with problems is never edited. The command prints the problems like `check` does and exits with 1."'
        self.write(*OLD, "10  12:00  a 1")
        before = self.files()
        for more in ((), ("-o", self.folder / "new.cue")):
            out = self.cli("convert", self.file, "--to", 2, *more, code=1, msg=rule)
            self.assertTrue(out.startswith(f"{self.file}:11: "), rule)
        self.assertEqual(self.files(), before, rule)

    def test_retime_checks_the_times_of_all(self):
        rule = '"A command never leaves a sheet with problems behind. It refuses instead."'
        self.write("CUES 2", "cue 1 at 0:01.5", "  a 1", "cue 2 after 5", "  a 2", "cue 3 at 0:08", "  a 3")
        before = self.lines()
        self.cli("retime", self.file, "-2", code=1, msg="a cue can't start before the show")
        self.cli("retime", self.file, "-2", "--from", "3", code=1, msg=rule)
        self.assertEqual(self.lines(), before, rule)
        self.cli("retime", self.file, "-1", "--from", "2")
        self.assertEqual(self.times(), ["0:01.5", "0:05.5", "0:07"], '"`--from` an `after` cue gives that cue `at` with its new time."')
