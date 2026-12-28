Our web player wants WebVTT, so subs has to handle that next to SRT. What we agreed on is in `docs/webvtt.md`.

- Every command reads both. Go by the content, not by the file name, because people rename files.
- What is written depends on the extension of `-o`: `.srt` or `.vtt`, in any case; another one is wrong use. Without `-o`, `shift` writes the format it read.
- New command `convert FILE -o OUT`: changes the format, leaves the subtitles as they are.
- When a WebVTT file is written as WebVTT again, nothing gets lost: header, notes, styles, names, settings and tags all stay, and a note stays in front of the subtitle it was in front of.
- `shift FILE SECONDS --from TIME` moves only the subtitles that start at that time or later.
- New command `join FILE FILE... --at TIME -o OUT` puts a film together that came in parts: `join a.srt b.vtt c.srt --at 48:12.5 --at 1:35:00 -o film.vtt`. There is one `--at` for each file after the first and it says when that part begins. A different number of them is wrong use.

TIME on the command line is `H:MM:SS` or `MM:SS`, with or without decimals.

SRT files must come out exactly as they do now. Please add tests, and update the README and the docs.
