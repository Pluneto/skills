# clubroll

The member list of a sports club in one JSON file. Python 3 standard library only.

    python3 -m clubroll add "Ada Example" [--email E] [--phone P] [--born 1990-12-31]
    python3 -m clubroll list [--all]
    python3 -m clubroll leave 7
    python3 -m clubroll newsletter 7 yes|no|refused
    python3 -m clubroll mailing
    python3 -m clubroll export members.csv
    python3 -m clubroll import members.csv [--dry-run]

The list is `members.json`, or the file named by `CLUBROLL`. What is in it and what is allowed:
[docs/members.md](docs/members.md).

Exit codes: 0 done, 1 refused (`clubroll: <message>` on stderr), 2 wrong command line.

Tests: `python3 -m unittest`
