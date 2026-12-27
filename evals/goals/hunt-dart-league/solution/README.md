# league

Keeps the results of an amateur dart league and gives out tables, rankings and match days to the captains' phones, the newspaper and the screen in the clubhouse.

    python3 -m league serve --data data --port 8040
    python3 -m league import --data data results.csv
    python3 -m league table --data data --season 2026
    python3 -m unittest

| Command | What |
|---|---|
| `serve` | runs the service on `127.0.0.1` and prints `listening on http://127.0.0.1:8040`; with `--port 0` it takes a free port and prints that one |
| `import SHEET` | reads results from a sheet that a pub without internet sent in; can be run while the service is running; ends with `imported 3, refused 1` |
| `table` | prints a table for the notice board; with `--until 2026-03-08` as it stood at the end of that day, between a line `Season 2026, up to 8 March 2026` and a line `open: 3` for the matches still to be played |

`table` prints one line for each team:

    1. Kestrels  4 pts  14:6  61.30

Exit codes: 0 fine, 1 something was refused, 2 wrong use of the command.

- [docs/rules.md](docs/rules.md): how the league counts
- [docs/api.md](docs/api.md): the addresses of the service
- [docs/data.md](docs/data.md): the data folder and the sheets
