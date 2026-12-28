# askbuy

Purchase requests of a small arts centre: somebody asks, somebody approves, somebody buys. One SQLite file, Python 3
standard library only.

    python3 -m askbuy person add Ada --role member --team Stage
    python3 -m askbuy person role Ada head
    python3 -m askbuy person leave Ada
    python3 -m askbuy person list
    python3 -m askbuy ask "Ladder" 250 [--team Stage]
    python3 -m askbuy show 12
    python3 -m askbuy list [--status open] [--team Stage]
    python3 -m askbuy approve 12
    python3 -m askbuy reject 12 "we have one"
    python3 -m askbuy change 12 280
    python3 -m askbuy withdraw 12
    python3 -m askbuy bought 12 239.90
    python3 -m askbuy todo
    python3 -m askbuy deputy Cy 2026-07-01 2026-07-14
    python3 -m askbuy deputy --end
    python3 -m askbuy budget Stage 2026 1000
    python3 -m askbuy budgets 2026
    python3 -m askbuy log [12]
    python3 -m askbuy export 2026 FILE.csv

The database is `askbuy.db`, or the file named by `ASKBUY_DB`. Who you are is in `ASKBUY_USER`. For tests, `ASKBUY_TODAY`
replaces the date of today.

- [docs/people.md](docs/people.md): roles and what they may do
- [docs/requests.md](docs/requests.md): requests, money, the log and the export
- [docs/database.md](docs/database.md): the database and its versions

Exit codes: 0 done, 1 refused (`askbuy: <message>` on stderr), 2 wrong command line.

Tests: `python3 -m unittest`
