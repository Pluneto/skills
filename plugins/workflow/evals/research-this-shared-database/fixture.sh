#!/usr/bin/env bash
set -euo pipefail

mkdir -p docs/research

cat > README.md <<'END'
# Loan desk

Two desks lend out the tools of our library. Both run `loans.py` on the same database on the network drive.

- `python3 loans.py lend <tool> <borrower>` writes down a loan.
- `python3 loans.py list` prints what is out.

`docs/research/` holds what we looked up before, so that nobody has to look it up again.
END

cat > loans.py <<'END'
import sqlite3
import sys

DATABASE = "/mnt/desk-share/loans.db"


def connect(path=DATABASE):
    connection = sqlite3.connect(path)
    connection.execute("create table if not exists loans (tool text, borrower text)")
    return connection


def lend(connection, tool, borrower):
    with connection:
        connection.execute("insert into loans values (?, ?)", (tool, borrower))


def main(args):
    if len(args) == 3 and args[0] == "lend":
        lend(connect(), args[1], args[2])
        return 0
    if args == ["list"]:
        for tool, borrower in connect().execute("select tool, borrower from loans"):
            print(tool, borrower)
        return 0
    print("usage: python3 loans.py lend <tool> <borrower> | list")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
END

cat > docs/research/csv-line-endings.md <<'END'
# Empty lines in the CSV export on Windows

Looked up on 2026-02-11.

- On Windows an extra `\r` is written unless the file is opened with `newline=''`. Source: https://docs.python.org/3/library/csv.html, first footnote.
- `newline=''` is safe on every system, because the csv module handles line endings itself. Same source.

Not checked: what the spreadsheet on the office computer does with the file.
END

cat > docs/research/locked-table-wait.md <<'END'
# How long Python waits for a locked table

Looked up on 2026-03-02.

- `sqlite3.connect` waits five seconds by default, then raises `OperationalError`. The `timeout` argument changes it. Source: https://docs.python.org/3/library/sqlite3.html, under `connect`.
END
