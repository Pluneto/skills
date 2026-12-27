# giving

Keeps the gifts of a small charity and writes the yearly thank-you letters.

    python3 -m giving import FILE.csv
    python3 -m giving letter WHO YEAR
    python3 -m giving summary YEAR
    python3 -m giving donors

The data is in `giving.json` in the current folder, or the path in `GIVING_FILE`.
`WHO` is the email address or the name of a donor.

`letter` prints:

    Dear Zoë Müller,

    in 2025 you gave EUR 1,234.50 in 3 gifts:

      2025-01-05  EUR 50.00
      ...

    Thank you!

Gifts are listed by date. Money that was paid back is listed too, with a minus sign, and
lowers the total, but is not counted as a gift. `letter` for somebody unknown ends with
exit code 2.

`summary` prints `2025: EUR 10,000.00 from 42 donors`, counting donors with a gift in that
year. `donors` prints one line per donor, `NAME <EMAIL>`, in the order they were added.

`docs/importing.md` explains the import and the data file.

Tests: `python3 -m unittest`
