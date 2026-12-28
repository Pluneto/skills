# jot

Markdown notes in a folder, with links between them. Python 3 standard library only.

    python3 -m jot new "projects/Garden shed"
    python3 -m jot list
    python3 -m jot links "projects/Garden shed"
    python3 -m jot backlinks "projects/Garden shed"
    python3 -m jot check
    python3 -m jot pin "projects/Garden shed"
    python3 -m jot pins
    python3 -m jot mv "projects/Garden shed" done/ [--dry-run]

The notes are in `notes/`, or in the folder named by `JOT`. A note is named by its path in there, with or
without `.md`. How links work: [docs/links.md](docs/links.md).

`links` prints one line per link, `<target as written> -> <path>`, with `?` as path when it is broken.
`check` prints the broken links of all notes and exits with 1 if there are any.

`mv` renames or moves a note or a folder and keeps all links and pins working. With `--dry-run` it only lists
the notes whose text would change.

Exit codes: 0 fine, 1 refused or problems found (`jot: <message>` on stderr), 2 wrong command line.

Tests: `python3 -m unittest`
