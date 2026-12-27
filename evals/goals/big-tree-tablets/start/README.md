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

`pack` fills an empty folder with the trees of some streets, for a tablet. What people enter on the tablet has to be
typed into the book by hand so far. `due` lists the trees that were not checked since a day, the longest waiting first.
`streets` counts the trees of each street. There is a book from 2023 in `sample/` to try things out.

The book is `trees.csv` in the current folder, or in the folder named by `TREEBOOK`. For tests, `TREEBOOK_TODAY`
replaces the date of today.

- [docs/book.md](docs/book.md): the files of the office
- [docs/tablet.md](docs/tablet.md): the folder of a tablet
- [docs/rules.md](docs/rules.md): what counts as a correct entry

Exit codes: 0 done, 1 refused (`treebook: <message>` on stderr), 2 wrong command line.

Tests: `python3 -m unittest`
