# warm

Splits the heating costs of a house between the people who live there.

    python3 -m warm bills house --year 2025
    python3 -m warm issue house --year 2025
    python3 -m warm correct house --year 2025
    python3 -m warm compare house 2024 2025
    python3 -m warm use house --year 2025
    python3 -m warm check house
    python3 -m unittest

`house` is a folder, described in [docs/files.md](docs/files.md). How the costs are split is in [docs/rules.md](docs/rules.md).

| Command | What |
|---|---|
| `bills HOUSE [--year YEAR]` | prints the bills of a year, without `--year` those of all years, each year under a line `== 2025 ==` |
| `issue HOUSE --year YEAR` | keeps the bills in `issued/`, as they are sent out; refused if that year has been issued |
| `correct HOUSE --year YEAR` | compares what was sent out with the right bills, prints `2L  Okafor  1298.91 -> 1301.20  +2.29` for everybody whose total changes and `sum  4610.01 -> 4608.20  -1.81` at the end, and keeps the right bills in `issued/`; prints `nothing to correct` if all totals were right |
| `compare HOUSE YEAR YEAR` | prints what each flat costs in two years: `1L  1204.10  1188.32` |
| `use HOUSE --year YEAR` | prints the heat used in each month: `1L  2025-01  1620 kWh` |
| `check HOUSE` | prints what can't be right as `FLAT: message` |

A bill is one line, `FLAT  NAME  DAYS days  HEAT kWh  TOTAL`:

    1L  Berg  365 days  9120 kWh  1188.32

Exit codes: 0 fine, 1 there is a problem with the house, 2 wrong use of the command. All commands but `check` stop if `check` would find something, and print it on standard error.

From Python: `warm.bills(warm.load("house"), "2025")` returns a list of bills with `flat`, `name`, `days` (`int`), `kwh` and `total` (`Decimal`).
