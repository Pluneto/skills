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


WEB = """WEBVTT - our film
Kind: captions

NOTE made by hand

STYLE
::cue { color: yellow }

NOTE the opening

intro
00:01.000 --> 00:03.000 line:0 align:start
<v Ann>Hi <b.loud>you</b> &amp; me <00:02.000>3 &lt; 5

00:00:05.000 --> 00:00:06.000
Bye

NOTE the end
"""


class WebVtt(SubsTest):
    def test_shift_keeps_everything(self):
        out = self.run_subs("shift", self.file(WEB), "1")[1]
        self.assertEqual(out, WEB.replace("00:01.000 --> 00:03.000", "00:00:02.000 --> 00:00:04.000")
                         .replace("<00:02.000>", "<00:00:03.000>").replace("00:00:05.000 --> 00:00:06", "00:00:06.000 --> 00:00:07"))

    def convert(self, text, name="out.srt"):
        code, _, err = self.run_subs("convert", self.file(text, "in.txt"), "-o", self.folder / name)
        self.assertEqual(code, 0, err)
        return (self.folder / name).read_bytes().decode()

    def test_to_srt(self):
        self.assertEqual(self.convert(WEB), "1\n00:00:01,000 --> 00:00:03,000\nHi <b>you</b> & me 3 < 5\n\n"
                                            "2\n00:00:05,000 --> 00:00:06,000\nBye\n")

    def test_to_vtt(self):
        text = FILM.replace("there", "<font color=red>there</font> &amp;").replace("\n", "\r\n")
        self.assertEqual(self.convert(text, "out.VTT"), "WEBVTT\r\n\r\n00:00:01.000 --> 00:00:02.500\r\nHello <i>there &amp;amp;</i>"
                         "\r\n\r\n00:00:04.000 --> 00:00:05.000\r\nTwo lines\r\n3 &lt; 5 &amp; so on\r\n")

    def test_check_lines(self):
        path = self.file(WEB.replace("Bye", ""))
        self.assertEqual(self.run_subs("check", path)[:2], (1, f"{path}:15: has no text\n"))

    def test_wrong_output(self):
        self.assertEqual(self.run_subs("convert", self.file(WEB), "-o", self.folder / "out.txt")[0], 2)


class Parts(SubsTest):
    def test_from(self):
        out = self.run_subs("shift", self.file(FILM), "-4.5", "--from", "00:04")[1]
        self.assertIn("00:00:01,000 --> 00:00:02,500", out)
        self.assertIn("1\n00:00:00,000 --> 00:00:00,500\nTwo", out)

    def test_join(self):
        first, second, out = self.file(FILM), self.file(WEB, "b.vtt"), self.folder / "film.vtt"
        self.assertEqual(self.run_subs("join", first, second, "--at", "1:00:00.5", "-o", out)[0], 0)
        text = out.read_text()
        self.assertTrue(text.startswith("WEBVTT\n\nNOTE made by hand\n\nSTYLE\n::cue"))
        self.assertIn("NOTE the opening\n\nintro\n01:00:01.500 --> 01:00:03.500 line:0 align:start\n", text)
        self.assertIn("<01:00:02.500>", text)

    def test_join_needs_times(self):
        path = self.file(FILM)
        self.assertEqual(self.run_subs("join", path, path, "-o", self.folder / "x.srt")[0], 2)
        self.assertFalse((self.folder / "x.srt").exists())
