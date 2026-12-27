# subs

A command line tool for the subtitles of a small film club.

    python3 -m subs check film.srt
    python3 -m subs shift film.srt -2.5 -o film-fixed.srt
    python3 -m unittest

| Command | What |
|---|---|
| `check FILE` | prints one line per problem, `film.srt:12: message`, and exits with 1 if there are any |
| `shift FILE SECONDS [-o OUT]` | moves every subtitle; without `-o` the result goes to standard output |

`-o` may be the file that is being read. How files are read and written is in [docs/format.md](docs/format.md); every command keeps to it.

Exit codes: 0 fine, 1 a problem with a file, 2 wrong use of the command. A command that fails writes its message to standard error, and leaves the output file as it was.
