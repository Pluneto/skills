# treebook

The book of the street trees of a small town. The office keeps it in a CSV file, people who check trees take a tablet
along. Python 3 standard library only.

    python3 -m treebook add lime "Mill Lane" [--height 12.5] [--girth 180] [--note N]
    python3 -m treebook set 12 height 13.0
    python3 -m treebook fell 12 [--on 2026-03-01]
    python3 -m treebook list [--street "Mill Lane"]
    python3 -m treebook due --before 2025-01-01 [--street "Mill Lane"]
    python3 -m treebook streets
    python3 -m treebook show 12
    python3 -m treebook history 12
    python3 -m treebook pack FOLDER --name T1 --street "Mill Lane" [--street ...]
    python3 -m treebook sync FOLDER [--dry-run]
    python3 -m treebook conflicts
    python3 -m treebook resolve 12 height T1|book

`pack` fills an empty folder with the trees of some streets, for a tablet. `sync` brings the folder and the book
together, in both directions. It exits 3 when there are conflicts or files it had to skip. `resolve` settles a
conflict with the value of the tablet or of the book. `due` lists the trees that were not checked since a day, the longest waiting first.
`streets` counts the trees of each street. There is a book from 2023 in `sample/` to try things out.

The book is `trees.csv` in the current folder, or in the folder named by `TREEBOOK`. For tests, `TREEBOOK_TODAY`
replaces the date of today.

- [docs/book.md](docs/book.md): the files of the office
- [docs/tablet.md](docs/tablet.md): the folder of a tablet
- [docs/rules.md](docs/rules.md): what counts as a correct entry

Exit codes: 0 done, 1 refused (`treebook: <message>` on stderr), 2 wrong command line.

Tests: `python3 -m unittest`
