# subs

A command line tool for the subtitles of a small film club. It handles SRT and WebVTT.

    python3 -m subs check film.srt
    python3 -m subs shift film.srt -2.5 -o film-fixed.srt
    python3 -m unittest

| Command | What |
|---|---|
| `check FILE` | prints one line per problem, `film.srt:12: message`, and exits with 1 if there are any |
| `shift FILE SECONDS [--from TIME] [-o OUT]` | moves every subtitle, or those that start at TIME or later; without `-o` the result goes to standard output |
| `convert FILE -o OUT` | changes the format |
| `join FILE FILE... --at TIME... -o OUT` | puts parts together; one `--at` for each file after the first says when it begins |

The format that is read depends on the content, the one that is written on the extension of `-o`, `.srt` or `.vtt`. TIME is `H:MM:SS` or `MM:SS`, with or without decimals.

`-o` may be the file that is being read. How files are read and written is in [docs/format.md](docs/format.md) and [docs/webvtt.md](docs/webvtt.md); every command keeps to it.

Exit codes: 0 fine, 1 a problem with a file, 2 wrong use of the command. A command that fails writes its message to standard error, and leaves the output file as it was.
