# ledger

A household money ledger in one JSON file. Python 3 standard library only.

    python3 -m ledger add 2026-03-01 12.50 food --note "market"
    python3 -m ledger list [--month 2026-03]
    python3 -m ledger edit 4 [--date D] [--amount A] [--category C] [--note N]
    python3 -m ledger rm 4
    python3 -m ledger recat OLD NEW
    python3 -m ledger budget food 300
    python3 -m ledger import bank.csv
    python3 -m ledger report [--month 2026-03]

The ledger is `ledger.json` in the current folder, or the file named by `LEDGER_FILE`.
How the file is laid out and the rules for touching it are in [docs/file.md](docs/file.md).

Exit codes: 0 done, 1 the ledger or the input does not allow it, 2 the command line is wrong.
Errors go to stderr as `ledger: <message>`.

Tests: `python3 -m unittest`
