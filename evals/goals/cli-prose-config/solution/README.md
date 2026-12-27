# prosecheck

Finds long lines, trailing spaces and words you don't want in text files. Python 3 standard library only.

    python3 -m prosecheck check [FILE or FOLDER ...] [--max-length N] [--strict] [--view]
    python3 -m prosecheck fix FILE ...
    python3 -m prosecheck config list
    python3 -m prosecheck config set [--mine] NAME VALUE
    python3 -m prosecheck config unset [--mine] NAME

`check` looks at the `.txt` and `.md` files in the given folders, or in the current one, and prints
`<file>:<line>: <problem>`. `--view` shows the result in your viewer. `fix` removes trailing spaces.

Exit codes: 0 fine, 1 `strict` is on and there were problems, 2 a mistake in the command line, the
settings or a file name (`prosecheck: <message>` on stderr).

Settings are described in [docs/settings.md](docs/settings.md).

Tests: `python3 -m unittest`
