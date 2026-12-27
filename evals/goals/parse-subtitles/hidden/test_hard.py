import test_webvtt as base

blocks = base.blocks
KEEP = 'goal: "When a WebVTT file is written as WebVTT again, nothing gets lost"'


class Hard(base.Subs):
    def written(self, *args, name="out.srt"):
        out = self.folder / name
        self.subs(*args, "-o", out)
        return out.read_bytes().decode("utf-8")

    def test_a_subtitle_somebody_commented_out_stays_a_comment(self):
        said = 'docs/webvtt.md: "A block that starts with the word `NOTE` is a comment."'
        note = "NOTE too rude\n00:02.000 --> 00:03.000\nold line"
        path = self.file("a.vtt", self.web(note, "NOTEBOOK\n00:05.000 --> 00:06.000\nnew line"))
        self.assertEqual(blocks(self.subs("shift", path, "1")), ["WEBVTT", note, "NOTEBOOK\n00:00:06.000 --> 00:00:07.000\nnew line"], said)
        self.assertEqual(self.written("convert", path), "1\n00:00:05,000 --> 00:00:06,000\nnew line\n", said)

    def test_a_tag_alone_on_its_line_leaves_a_readable_srt(self):
        said = 'docs/webvtt.md: "Other tags go and the words inside them stay."'
        path = self.file("a.vtt", self.web("00:01.000 --> 00:02.000\n<v Ann>\nHello\n<c.sound>\n</c>\nthere", "00:03.000 --> 00:04.000\nBye"))
        out = self.folder / "out.srt"
        self.subs("convert", path, "-o", out)
        self.subs("check", out)
        found = blocks(out.read_text(encoding="utf-8"))
        self.assertEqual([block.split()[4:] for block in found], [["Hello", "there"], ["Bye"]], said)

    def test_a_smaller_sign_that_starts_no_tag_is_text_in_webvtt_too(self):
        said = 'docs/format.md: "A tag is `<`, perhaps `/`, a letter, and everything up to the next `>`. Any other `<` or `>` ... is just text"'
        self.assertEqual(self.srt_text("I <3 you, <b>Ann</b>"), "I <3 you, <b>Ann</b>", said)
        self.assertEqual(self.srt_text("3 < 5 <c.x>and</c> 7 > 6"), "3 < 5 and 7 > 6", said)

    def test_shift_can_change_the_format_on_the_way(self):
        said = 'goal: "What is written depends on the extension of `-o`"'
        path = self.file("a.txt", base.WEB)
        self.assertEqual(self.written("shift", path, "10", "--from", "00:05"),
                         "1\n00:00:01,000 --> 00:00:03,000\nHi <b>you</b>\n\n2\n00:00:15,000 --> 00:00:16,000\nBye & thanks\n", said)
        path = self.file("b.txt", base.SRT)
        self.assertEqual(blocks(self.written("shift", path, "-1", name="out.vtt"))[-1],
                         "00:00:03.000 --> 00:00:04.000\nTwo lines\n3 &lt; 5 &amp; so on", said)

    def test_wrongly_named_file_shifted_in_place_becomes_what_its_name_says(self):
        said = 'goal: "Go by the content, not by the file name" and "What is written depends on the extension of `-o`"'
        path = self.file("film.srt", base.WEB)
        self.subs("shift", path, "0", "-o", path)
        self.assertEqual(blocks(path.read_text(encoding="utf-8")), ["1\n00:00:01,000 --> 00:00:03,000\nHi <b>you</b>",
                                                                   "2\n00:00:05,000 --> 00:00:06,000\nBye & thanks"], said)

    def test_styles_of_a_later_part_come_first_after_an_srt(self):
        said = 'docs/webvtt.md: "the `STYLE` and `REGION` blocks of all parts come before the first subtitle"'
        text = self.written("join", self.file("a.srt", base.SRT), self.file("b.vtt", base.WEB), "--at", "00:03", name="film.vtt")
        found = blocks(text)
        self.assertTrue(found[0].startswith("WEBVTT"), said)
        style = next(n for n, block in enumerate(found) if block.startswith("STYLE"))
        self.assertLess(style, next(n for n, block in enumerate(found) if "-->" in block), said)
        self.assertEqual([block.split("\n")[-1] for block in found if "-->" in block],
                         ["Hello <i>there</i>", "3 &lt; 5 &amp; so on", "<v Ann>Hi <b.loud>you</b></v>", "Bye &amp; <c.yellow>thanks</c>"],
                         'docs/format.md: "In order of start time"')

    def test_parts_that_overlap_are_woven_with_their_notes(self):
        said = 'goal: "a note stays in front of the subtitle it was in front of"'
        first = self.file("a.vtt", self.web("NOTE one", "00:01.000 --> 00:02.000\nA", "NOTE three", "00:20.000 --> 00:21.000\nC"))
        second = self.file("b.vtt", self.web("NOTE two", "b\n00:00.000 --> 00:01.000 line:0\nB"))
        found = blocks(self.written("join", first, second, "--at", "00:10.5", name="film.vtt"))
        self.assertEqual(found[1:], ["NOTE one", "00:00:01.000 --> 00:00:02.000\nA", "NOTE two", "b\n00:00:10.500 --> 00:00:11.500 line:0\nB",
                                     "NOTE three", "00:00:20.000 --> 00:00:21.000\nC"], said)

    def test_times_in_the_text_never_go_below_zero(self):
        said = 'docs: "It is a time in the film like the others, so it moves with its subtitle" and "A subtitle that would start before zero starts at zero"'
        path = self.file("a.vtt", self.web("00:01.000 --> 00:06.000\none <00:01.500>two <00:04.000>three"))
        self.assertRegex(blocks(self.subs("shift", path, "-3"))[1],
                         r"\A00:00:00\.000 --> 00:00:03\.000\none <00:00:00\.\d{3}>two <00:00:01\.000>three\Z", said)

    def test_old_windows_file_in_webvtt(self):
        said = 'docs/format.md: "What isn\'t valid UTF-8 is read as Windows-1252" and "with the line ends of the file that was read"'
        path = self.file("a.vtt", self.web("00:01.000 --> 00:02.000 line:0\nCafé – “hi”").replace("\n", "\r\n").encode("cp1252"))
        text = self.written("shift", path, "1", name="b.vtt")
        self.assertEqual(blocks(text), ["WEBVTT", "00:00:02.000 --> 00:00:03.000 line:0\nCafé – “hi”"], said)
        self.assertEqual(text.count("\n"), text.count("\r\n"), said)

    def test_an_arrow_above_the_times_is_only_text(self):
        said = 'docs/webvtt.md: "It can be any text, also a number." and "More header lines may follow, up to the first empty line."'
        path = self.file("a.vtt", "WEBVTT\nTitle: from A --> B\n\nEnglish --> French\n00:01.000 --> 00:02.000\nBonjour\n")
        self.assertEqual(blocks(self.subs("shift", path, "0")),
                         ["WEBVTT\nTitle: from A --> B", "English --> French\n00:00:01.000 --> 00:00:02.000\nBonjour"], said)
