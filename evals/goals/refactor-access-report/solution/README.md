# accessreport

Traffic report from web server logs.

    python3 -m accessreport FILE ... [--top N] [--site PREFIX] [--by day]

A file can be plain or `.gz`, and `-` is standard input. All files together give one report:

    requests        1204
    page views      830
    visitors        57
    visits          71
    bytes           10485760
    median time     12 ms
    slowest 5%      340 ms
    errors          3.2%
    unreadable lines  2

    top pages
       210  /
        98  /news

- `--top N` shows N pages instead of 10, `--top 0` leaves the list out
- `--site PREFIX` only counts requests whose path starts with PREFIX
- `--by day` prints one report for each UTC day that has requests, each under a line like
  `== 2026-11-03 ==`. A visit belongs to the day on which it starts. Unreadable lines belong to
  no day and are printed once at the end.

If a file can't be opened, nothing is printed on standard output, the reason is on standard
error and the exit code is 2. `docs/counting.md` explains the numbers.

Tests: `python3 -m unittest`
