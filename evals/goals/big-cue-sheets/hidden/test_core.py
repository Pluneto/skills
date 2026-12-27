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


class Core(Sheets):
    def test_example_is_fine(self):
        self.write(*BOAT)
        self.assertEqual(self.cli("check", self.file), "")

    def test_show(self):
        self.write(*BOAT)
        self.assertEqual(self.cli("show", self.file), "1  0:00  fade 0  house 100, wash 50\n"
                         "2  1:30  house 0, wash +20, front 90  lights down\n2.5  1:34.5  fade 3.5  out\n")

    def test_state(self):
        self.write(*BOAT)
        self.assertEqual(self.state(1), {"house": "100", "front": "50", "side-left": "50"})
        self.assertEqual(self.state(2), {"front": "90", "side-left": "70"})
        self.assertEqual(self.state("2.5"), {})

    def test_after_counts_from_the_cue_before(self):
        self.write("CUES 2", "cue 1 at 0:58.5", "  a 1", "cue 2 after 0.5", "  a 2", "cue 3 after 600", "  a 3", "cue 4 at 11:00", "  a 4")
        self.assertEqual(self.times(), ["0:58.5", "0:59", "10:59", "11:00"])

    def test_problems_in_cue_lines(self):
        good = ["CUES 2", "cue 1 at 0:00", "  a 1"]
        for line in ("cue 2 at 0:10.55", "cue 2 after 600.1", "cue 2 after 0.55", "cue 2 at 0:10 fade 601", "cue 2 0:10", "cue 2 at 0:10 \"open",
                     "cue 2 at 0:10 \"note\" fade 3", "cue 0.5 at 0:10", "cue 2.55 at 0:10"):
            with self.subTest(line=line):
                self.assertIn(4, self.problem_lines(*good, line, "  a 2"))

    def test_first_cue_cannot_follow(self):
        self.assertIn(2, self.problem_lines("CUES 2", "cue 1 after 3", "  a 1"))

    def test_cue_without_changes(self):
        self.assertEqual(self.problem_lines("CUES 2", "cue 1 at 0:00", "", "# nothing", "cue 2 at 0:10", "  a 1", "cue 3 at 0:20"), [2, 7])

    def test_problems_in_changes(self):
        found = self.problem_lines("CUES 2", "cue 1 at 0:00", "  a 101", "  b", "  c 5", "  c 6", "  D 1", "  f 1")
        self.assertEqual([line for line in found if line != 5], [3, 4, 6, 7])

    def test_problems_in_groups(self):
        found = self.problem_lines("CUES 2", "group a = b, c", "group a = d", "group e = B", "cue 1 at 0:00", "  a 1", "group f = b")
        self.assertEqual([line for line in found if line != 2], [3, 4, 7])

    def test_relative_levels(self):
        self.write("CUES 2", "group g = a, b, c", "cue 1 at 0:00", "  a 90", "  b 10", "cue 2 at 0:10", "  g +20", "cue 3 at 0:20", "  g -40")
        self.assertEqual(self.state(2), {"a": "100", "b": "30", "c": "20"})
        self.assertEqual(self.state(3), {"a": "60"})

    def test_own_line_beats_the_group(self):
        self.write("CUES 2", "group g = a, b", "cue 1 at 0:00", "  a 10", "  g 50", "cue 2 at 0:10", "  g 80", "  a +5")
        self.assertEqual((self.state(1), self.state(2)), ({"a": "10", "b": "50"}, {"a": "15", "b": "80"}))

    def test_add_with_time(self):
        self.write(*BOAT[:12])
        self.cli("add", self.file, "3", "2:00.5", "wash -10, spot 5", "--fade", "1.5", "--note", "slow")
        self.assertEqual(self.tidy(), [*BOAT[:12], 'cue 3 at 2:00.5 fade 1.5 "slow"', "  wash -10", "  spot 5"])

    def test_add_with_after(self):
        self.write(*BOAT, "cue 9 at 9:00", "  house 5")
        self.cli("add", self.file, "2.6", "spot 50", "--after", "3")
        self.assertEqual(self.tidy(), [*BOAT, "cue 2.6 after 3", "  spot 50", "cue 9 at 9:00", "  house 5"])

    def test_version_1_refuses_new_options(self):
        self.write(*OLD)
        self.cli("add", self.file, "3", "spot 5", "--after", "3", code=1)
        self.cli("add", self.file, "3", "2:00", "spot 5", "--fade", "3", code=1)
        self.assertEqual(self.lines(), OLD)

    def test_remove_before_a_following_cue(self):
        self.write(*BOAT)
        self.cli("remove", self.file, "2")
        self.assertEqual(self.lines(), [*BOAT[:8], "cue 2.5 at 1:34.5 fade 3.5", "  out"])

    def test_retime(self):
        self.write(*BOAT, "cue 3 at 2:00", "  a 1")
        self.cli("retime", self.file, "+5", "--from", "2")
        self.assertEqual(self.lines(), [*BOAT[:8], 'cue 2 at 1:35 "lights down"', *BOAT[9:], "cue 3 at 2:05", "  a 1"])
        self.assertEqual(self.times(), ["0:00", "1:35", "1:39.5", "2:05"])

    def test_retime_from_a_following_cue(self):
        self.write(*BOAT)
        self.cli("retime", self.file, "+5", "--from", "2.5")
        self.assertEqual(self.lines(), [*BOAT[:12], "cue 2.5 at 1:39.5 fade 3.5", "  out"])

    def test_convert_to_2(self):
        self.write(*OLD)
        before = self.file.read_bytes()
        self.cli("convert", self.file, "--to", 2)
        self.assertEqual(self.lines(), ["CUES 2", "title: The Winter Boat", "", "# first act", "cue 1 at 0:00", "  house 100",
                                        'cue 2 at 1:30 "lights down"', "  house 0", "  front 80", "", "cue 2.5 at 1:45", "  spot 50",
                                        "# the end", "cue 9 at 12:10", "  out"])
        self.assertEqual(self.files()["boat.cue.v1"], before)

    def test_convert_to_1(self):
        self.write("CUES 2", "title: X", "group wash = front, side", "", "# act", 'cue 1 at 0:00 "go"', "  house 100", "  wash 50", "cue 2 after 90",
                   "  house -30", "  wash +40", "", "cue 3 at 2:00", "  out")
        self.cli("convert", self.file, "--to", 1)
        self.assertEqual(self.lines(), ["CUES 1", "title: X", "", "# act", "1  0:00  house 100, front 50, side 50  # go",
                                        "2  1:30  house 70, front 90, side 90", "", "3  2:00  out"])
        self.assertIn("boat.cue.v2", self.files())

    def test_convert_to_another_file(self):
        self.write(*OLD)
        self.cli("convert", self.file, "--to", 2, "-o", self.folder / "new.cue")
        self.assertEqual((sorted(self.files()), self.lines()), (["boat.cue", "new.cue"], OLD))
        self.assertEqual(self.cli("compare", self.file, self.folder / "new.cue"), "")

    def test_convert_never_overwrites(self):
        self.write(*OLD)
        self.write("mine", name="boat.cue.v1")
        self.write("mine", name="new.cue")
        before = self.files()
        self.cli("convert", self.file, "--to", 2, code=1)
        self.cli("convert", self.file, "--to", 2, "-o", self.folder / "new.cue", code=1)
        self.assertEqual(self.files(), before)

    def test_already_that_version(self):
        self.write(*BOAT)
        before = self.files()
        self.assertEqual(self.cli("convert", self.file, "--to", 2), "already version 2\n")
        self.cli("convert", self.file, "--to", 2, "-o", self.folder / "new.cue")
        self.assertEqual(self.files(), before)

    def test_losses(self):
        self.write(*BOAT)
        before = self.files()
        self.assertCountEqual(self.cli("convert", self.file, "--to", 1, code=1).splitlines(), [
            f"{self.file}:6: fade is lost", f"{self.file}:13: fade is lost", f"{self.file}:13: part of a second is lost"])
        self.assertEqual(self.files(), before)

    def test_lossy(self):
        self.write(*BOAT)
        self.cli("convert", self.file, "--to", 1, "--lossy")
        self.assertEqual((self.times(), self.state(2)), (["0:00", "1:30", "1:34"], {"front": "90", "side-left": "70"}))
