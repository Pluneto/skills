# glasshouse

Records and shows the readings of greenhouse sensors. Python 3 standard library only.

    python3 -m glasshouse record bed-1 21.5 [--at 2026-03-01T10:00:00+01:00]
    python3 -m glasshouse show bed-1 [--from 2026-03-01] [--to 2026-03-31]
    python3 -m glasshouse stats bed-1 [--month 2026-03]
    python3 -m glasshouse sensors
    python3 -m glasshouse rename bed-1 bed-7
    python3 -m glasshouse forget bed-1
    python3 -m glasshouse archive --before 2026-01-01

The data is in `data/`, or in the folder named by `GLASSHOUSE`. See [docs/data.md](docs/data.md).

- `--from` and `--to` are days and both are included.
- `sensors` prints each sensor with its number of readings and the time of the last one.
- `rename` is refused if there is a sensor with the new name.
- `forget` deletes everything we have from a sensor.
- `archive` moves the readings before a day into compressed files. All commands still find them there.

Exit codes: 0 done, 1 refused (`glasshouse: <message>` on stderr), 2 wrong command line.

Tests: `python3 -m unittest`
