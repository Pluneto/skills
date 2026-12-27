import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FILM = """1
00:00:01,000 --> 00:00:02,500
Hello <i>there</i>

2
00:00:04,000 --> 00:00:05,000
Two lines
3 < 5 & so on
"""


class SubsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, text, name="film.srt"):
        path = self.folder / name
        path.write_bytes(text if isinstance(text, bytes) else text.encode())
        return str(path)

    def run_subs(self, *args):
        run = subprocess.run([sys.executable, "-m", "subs", *map(str, args)], capture_output=True, cwd=PROJECT, timeout=30)
        return run.returncode, run.stdout.decode(), run.stderr.decode()


class Shift(SubsTest):
    def test_shift(self):
        code, out, _ = self.run_subs("shift", self.file(FILM), "1.5")
        self.assertEqual(code, 0)
        self.assertEqual(out, FILM.replace("01,000 --> 00:00:02,500", "02,500 --> 00:00:04,000")
                         .replace("04,000 --> 00:00:05,000", "05,500 --> 00:00:06,500"))

    def test_before_zero(self):
        code, out, err = self.run_subs("shift", self.file(FILM), "-4.5")
        self.assertEqual((code, out.splitlines()[:2]), (0, ["1", "00:00:00,000 --> 00:00:00,500"]))
        self.assertIn("left out 1 subtitles", err)

    def test_forgiving(self):
        path = self.file("\ufeff7\r\n0:00:03.5 --> 0:00:04,25\r\nlater\r\n \r\n00:00:01,000 --> 00:00:02,000\r\nfirst".encode())
        self.assertEqual(self.run_subs("shift", path, "0")[1],
                         "1\r\n00:00:01,000 --> 00:00:02,000\r\nfirst\r\n\r\n2\r\n00:00:03,500 --> 00:00:04,250\r\nlater\r\n")

    def test_same_file(self):
        path = self.file(FILM)
        self.assertEqual(self.run_subs("shift", path, "1", "-o", path)[0], 0)
        self.assertIn("00:00:02,000", Path(path).read_text())


class Check(SubsTest):
    def test_problems(self):
        path = self.file("1\n00:00:05,000 --> 00:00:04,000\nx\n\n2\n00:00:06,000 --> 00:00:09,000\n\n3\n00:00:07,000 --> 00:00:08,000\ny\n")
        code, out, _ = self.run_subs("check", path)
        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), [f"{path}:2: ends before it starts", f"{path}:6: has no text",
                                            f"{path}:9: starts before the one on line 6 ends"])

    def test_fine(self):
        self.assertEqual(self.run_subs("check", self.file(FILM))[:2], (0, ""))

    def test_not_subtitles(self):
        path = self.file("hello\nworld\n")
        self.assertEqual(self.run_subs("check", path), (1, "", f"subs: {path}:1: expected a time line such as "
                                                              "00:00:01,000 --> 00:00:02,000\n"))
