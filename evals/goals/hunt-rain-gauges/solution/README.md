# rain

Brings together what the rain gauges of our valley measured: volunteers with a glass in the garden, automatic stations and the gauges of the water authority.

    python3 -m rain read rain.json week/*
    python3 -m rain days rain.json --month 2026-03
    python3 -m rain months rain.json --year 2026
    python3 -m rain peaks rain.json --year 2026
    python3 -m rain dry rain.json --year 2026
    python3 -m unittest

| Command | What |
|---|---|
| `read STORE FILE...` | reads files into the store and prints `read weir-2026-03.txt: 31 days` for each, with `, 1 not readable` behind it if there are such lines; the store is made if it isn't there |
| `days STORE --month MONTH [--place PLACE]` | prints the rain of each day: `Mill  2026-03-06  4.5 mm` |
| `months STORE --year YEAR` | prints the sum of each month and how many days were measured: `Mill  2026-03  61.4 mm  31 days` |
| `peaks STORE --year YEAR` | prints the hour with the most rain at each place that has an automatic gauge: `Weir  2026-03-12  11.2 mm  06-07` |
| `dry STORE --year YEAR` | prints the longest run of days with less than 0.2 mm at each place: `Mill  12 days  2026-03-03 to 2026-03-14`; a missing day ends a run, and of two equally long ones the earlier is printed. With `--json` it prints `{"year": 2026, "places": [...]}` with `place`, `days`, `from`, `to` and `missing`, the days that weren't measured between the first and the last one that was |

Places are in alphabetical order, days in order of time. A day that wasn't measured is not printed. Amounts are shown with one decimal.

Exit codes: 0 fine, 1 something couldn't be read, 2 wrong use of the command. Problems go to standard error.

- [docs/measuring.md](docs/measuring.md): what counts as the rain of a day
- [docs/files.md](docs/files.md): the three kinds of files and the store
