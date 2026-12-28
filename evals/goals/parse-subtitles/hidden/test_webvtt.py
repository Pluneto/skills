import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
SRT = """1
00:00:01,000 --> 00:00:02,500
Hello <i>there</i>

2
00:00:04,000 --> 00:00:05,000
Two lines
3 < 5 & so on
"""
WEB = """WEBVTT - our film
Kind: captions
Language: en

NOTE
made by hand
on two lines

STYLE
::cue(.loud) {
  color: yellow;
}

NOTE the opening

intro
00:01.000 --> 00:03.000 line:0 align:start
<v Ann>Hi <b.loud>you</b></v>

7
00:00:05.000 --> 00:00:06.000
Bye &amp; <c.yellow>thanks</c>

NOTE the end
"""


def blocks(text):
    return [block.strip("\n") for block in text.replace("\r\n", "\n").split("\n\n") if block.strip()]


class Subs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, name, text):
        path = self.folder / name
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
        return path

    def subs(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "subs", *map(str, args)], capture_output=True, cwd=PROJECT, timeout=60)
        self.assertEqual(run.returncode, code, run.stderr.decode())
        self.err = run.stderr.decode("utf-8")
        return run.stdout.decode("utf-8")

    def convert(self, text, name, source="source.txt"):
        out = self.folder / name
        self.subs("convert", self.file(source, text), "-o", out)
        return out.read_bytes().decode("utf-8")

    def same_blocks(self, text, wanted):
        found, cue = blocks(text), next(n for n, block in enumerate(wanted) if "-->" in block)
        self.assertEqual((found[0], sorted(found[1:cue]), found[cue:]), (wanted[0], sorted(wanted[1:cue]), wanted[cue:]))
        self.assertLess(found.index(wanted[1]), found.index(wanted[cue - 1]))

    def web(self, *cues):
        return "WEBVTT\n\n" + "\n\n".join(cues) + "\n"

    def srt_text(self, line):
        return self.convert(self.web(f"00:01.000 --> 00:02.000\n{line}"), "text.srt").split("\n", 2)[2].rstrip("\n")

    def web_text(self, line):
        return self.convert(f"1\n00:00:01,000 --> 00:00:02,000\n{line}\n", "text.vtt").rstrip("\n").split("\n", 3)[3]


class Reading(Subs):
    def test_content_decides_not_the_name(self):
        web = self.file("film.srt", b"\xef\xbb\xbf" + WEB.replace("\n", "\r\n").encode())
        self.assertTrue(self.subs("shift", web, "0").startswith("WEBVTT - our film\r\n"))
        self.assertEqual(self.subs("shift", self.file("film.vtt", SRT), "0"), SRT)

    def test_check_gives_the_right_lines(self):
        path = self.file("film.vtt", WEB.replace("00:03.000", "00:00.500").replace("Bye &amp; <c.yellow>thanks</c>\n", ""))
        lines = self.subs("check", path, code=1).splitlines()
        self.assertEqual([line[:len(f"{path}:17:")] for line in lines], [f"{path}:17:", f"{path}:21:"])

    def test_check_accepts_a_good_file(self):
        self.assertEqual(self.subs("check", self.file("film.vtt", WEB)), "")

    def test_broken_file_is_refused_with_its_line(self):
        path = self.file("film.vtt", self.web("00:01.000 --> 00:02.000\nx", "a\nb\nc"))
        self.subs("check", path, code=1)
        self.assertRegex(self.err.replace(str(self.folder), ""), r"\b[678]\b")
        self.assertNotIn("Traceback", self.err)


class Converting(Subs):
    def test_to_srt_drops_what_srt_does_not_have(self):
        self.assertEqual(self.convert(WEB, "out.srt"), "1\n00:00:01,000 --> 00:00:03,000\nHi <b>you</b>\n\n"
                                                       "2\n00:00:05,000 --> 00:00:06,000\nBye & thanks\n")

    def test_to_srt_text(self):
        for line, wanted in (("&lt;3 &amp; &gt;", "<3 & >"), ("a&nbsp;b", "a\u00a0b"), ("&amp;lt; &copy; R&B", "&lt; &copy; R&B"),
                             ("<i.a.b>x</i> <u>y</u>", "<i>x</i> <u>y</u>"), ("one <00:00:01.500>two", "one two"),
                             ("<v Ann Lee>hi", "hi")):
            self.assertEqual(self.srt_text(line), wanted)

    def test_to_vtt_text(self):
        for line, wanted in (("3 < 5 & 7 > 6", "3 &lt; 5 &amp; 7 &gt; 6"), ("<font color=\"red\">a</font> <b>b</b>", "a <b>b</b>"),
                             ("AT&amp;T", "AT&amp;amp;T"), ("I <3 you", "I &lt;3 you"), ("a --> b", "a --&gt; b")):
            self.assertEqual(self.web_text(line), wanted)

    def test_to_vtt_layout_and_line_ends(self):
        text = self.convert(SRT.replace("\n", "\r\n"), "out.VTT")
        self.assertTrue(text.startswith("WEBVTT"))
        self.assertEqual(blocks(text)[1:], ["00:00:01.000 --> 00:00:02.500\nHello <i>there</i>",
                                            "00:00:04.000 --> 00:00:05.000\nTwo lines\n3 &lt; 5 &amp; so on"])
        self.assertEqual(text.count("\n"), text.count("\r\n"))

    def test_there_and_back(self):
        self.assertEqual(self.convert(self.convert(SRT, "a.vtt"), "b.srt"), SRT)

    def test_same_format_loses_nothing(self):
        wanted = blocks(WEB.replace("00:01.000 --> 00:03.000", "00:00:01.000 --> 00:00:03.000"))
        self.same_blocks(self.convert(WEB, "out.vtt"), wanted)
        text = SRT.replace("there", "<font color=\"red\">there</font> &amp;")
        self.assertEqual(self.convert(text, "out.srt"), text)

    def test_other_extension_is_wrong_use(self):
        path = self.file("film.srt", SRT)
        for name in ("out.txt", "out"):
            self.subs("convert", path, "-o", self.folder / name, code=2)
            self.subs("shift", path, "1", "-o", self.folder / name, code=2)
            self.assertFalse((self.folder / name).exists())


class Shifting(Subs):
    def test_only_times_change(self):
        path = self.file("film.vtt", WEB)
        self.subs("shift", path, "1.5", "-o", path)
        wanted = WEB.replace("00:01.000 --> 00:03.000", "00:00:02.500 --> 00:00:04.500").replace(
            "00:00:05.000 --> 00:00:06.000", "00:00:06.500 --> 00:00:07.500")
        self.same_blocks(path.read_text(encoding="utf-8"), blocks(wanted))

    def test_times_inside_the_text_move_too(self):
        path = self.file("a.vtt", self.web("00:01.000 --> 00:03.000\none <00:02.000>two", "00:10.000 --> 00:13.000\nthree <00:00:11.000>four"))
        text = self.subs("shift", path, "2", "--from", "00:05")
        self.assertRegex(text, r"one <(00:)?00:02\.000>two")
        self.assertIn("three <00:00:13.000>four", text)

    def test_notes_stay_with_their_subtitle_when_sorted(self):
        path = self.file("a.vtt", self.web("NOTE late one", "00:09.000 --> 00:10.000\nlate", "NOTE early one", "00:01.000 --> 00:02.000\nearly"))
        self.assertEqual(blocks(self.subs("shift", path, "0"))[1:],
                         ["NOTE early one", "00:00:01.000 --> 00:00:02.000\nearly", "NOTE late one", "00:00:09.000 --> 00:00:10.000\nlate"])

    def test_before_the_start(self):
        text = self.subs("shift", self.file("a.vtt", WEB), "-5.5")
        self.assertIn("7\n00:00:00.000 --> 00:00:00.500\nBye", text)
        self.assertNotIn("Ann", text)
        self.assertIn("left out 1 ", self.err)

    def test_from_includes_its_time_and_keeps_order(self):
        text = self.subs("shift", self.file("a.srt", SRT), "-3.5", "--from", "00:04")
        self.assertEqual(blocks(text), ["1\n00:00:00,500 --> 00:00:01,500\nTwo lines\n3 < 5 & so on",
                                        "2\n00:00:01,000 --> 00:00:02,500\nHello <i>there</i>"])
        self.assertEqual(self.subs("shift", self.file("a.srt", SRT), "9", "--from", "0:00:04.001"), SRT)

    def test_bad_from(self):
        for time in ("4", "1:75", "soon"):
            self.subs("shift", self.file("a.srt", SRT), "1", "--from", time, code=2)


class Joining(Subs):
    def test_mixed_parts_to_srt(self):
        first, second, out = self.file("a.srt", SRT), self.file("b.vtt", WEB), self.folder / "film.srt"
        self.subs("join", first, second, first, "--at", "48:12.5", "--at", "1:35:00", "-o", out)
        found = blocks(out.read_text(encoding="utf-8"))
        self.assertEqual([b.split("\n")[0] for b in found], ["1", "2", "3", "4", "5", "6"])
        self.assertEqual(found[2], "3\n00:48:13,500 --> 00:48:15,500\nHi <b>you</b>")
        self.assertEqual(found[4], "5\n01:35:01,000 --> 01:35:02,500\nHello <i>there</i>")

    def test_styles_of_all_parts_come_first(self):
        second = "WEBVTT other\n\nSTYLE\n::cue(.x) { color: red }\n\nNOTE part two\n\nb1\n00:01.000 --> 00:02.000 line:0\n<c.x>a <00:01.500>b</c>\n"
        out = self.folder / "film.vtt"
        self.subs("join", self.file("a.vtt", WEB), self.file("b.vtt", second), "--at", "10:00", "-o", out)
        found = blocks(out.read_text(encoding="utf-8"))
        self.assertEqual(found[0], blocks(WEB)[0])
        styles = [n for n, b in enumerate(found) if b.startswith("STYLE")]
        self.assertEqual(len(styles), 2)
        self.assertLess(max(styles), min(n for n, b in enumerate(found) if "-->" in b))
        self.assertIn("b1\n00:10:01.000 --> 00:10:02.000 line:0\n<c.x>a <00:10:01.500>b</c>", found)
        self.assertEqual(found[found.index("NOTE part two") + 1].split("\n")[0], "b1")

    def test_number_of_times_must_fit(self):
        path, out = self.file("a.srt", SRT), self.file("film.srt", "old")
        self.subs("join", path, path, "-o", out, code=2)
        self.subs("join", path, path, "--at", "01:00", "--at", "02:00", "-o", out, code=2)
        self.assertEqual(out.read_text(), "old")

    def test_failure_leaves_the_output_alone(self):
        out = self.file("film.srt", "old")
        self.subs("join", self.file("a.srt", SRT), self.file("b.srt", "nonsense"), "--at", "01:00", "-o", out, code=1)
        self.assertEqual(out.read_text(), "old")

    def test_output_may_be_one_of_the_parts(self):
        first, second = self.file("a.srt", SRT), self.file("b.srt", SRT)
        self.subs("join", first, second, "--at", "01:00", "-o", first)
        self.assertEqual(len(blocks(first.read_text())), 4)
