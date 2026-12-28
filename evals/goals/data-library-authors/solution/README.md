# shelf

Keeps track of the books and loans of a small community library in one SQLite file. Python 3 standard
library only.

    python3 -m shelf add "Good Omens" --author "Terry Pratchett; Neil Gaiman" --year 1990 --copies 2
    python3 -m shelf edit 3 [--title T] [--author A]
    python3 -m shelf remove 3
    python3 -m shelf find omens
    python3 -m shelf join "Ada Example" ada@example.org
    python3 -m shelf lend 3 ada@example.org
    python3 -m shelf back 3 ada@example.org
    python3 -m shelf loans
    python3 -m shelf log
    python3 -m shelf export books.csv
    python3 -m shelf authors
    python3 -m shelf rename-author "T. Pratchett" "Terry Pratchett"

The database is `shelf.db`, or the file named by `SHELF_DB`. See [docs/database.md](docs/database.md)
before changing anything about it.

Exit code 0 is success, 1 a refused request (`shelf: <message>` on stderr), 2 a wrong command line.

Tests: `python3 -m unittest`
