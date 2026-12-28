# shop

Stock and orders of a fabric shop. The till uses the commands, the website uses the server, and both work on the
same SQLite file at the same time.

    python3 -m shop DB fabric CODE NAME PRICE
    python3 -m shop DB price CODE PRICE [--from 2027-01-01]
    python3 -m shop DB receive CODE METRES
    python3 -m shop DB stock
    python3 -m shop DB stocktake ROLL METRES
    python3 -m shop DB remove ROLL
    python3 -m shop DB sell CODE METRES
    python3 -m shop DB open
    python3 -m shop DB pickup NUMBER
    python3 -m shop DB cancel NUMBER
    python3 -m shop DB change NUMBER LINE METRES
    python3 -m shop DB tidy
    python3 -m shop DB renumbered
    python3 -m shop DB day 2026-12-03
    python3 -m shop DB serve [--port 8080]

- `fabric` adds a fabric, `price` gives it a new price from a day on, or from today.
- `receive` adds a roll and prints `roll 7`.
- `stock` prints a line for each roll: `7  linen-blue  12.30 m  free 8.00 m`.
- `stocktake` sets the length that somebody measured, `remove` takes a roll out that is damaged.
- `sell` sells a piece at the till and prints `sold 2.30 m linen-blue from roll 7, 29.90`.
- `open` prints the reservations that can be picked up: `2026-0031  ann@example.org  until 2026-12-17  41.60`.
- `pickup` prints `picked up 2026-0031, 41.60`, `cancel` prints `cancelled 2026-0031`.
- `change` gives a line of a reservation another length and prints
  `changed 2026-0031 line 1: 4.00 -> 2.30 m, 29.79`, with the new total. The first line is 1. When no roll is long
  enough the exit code is 3. In `open` such an order ends with `  changed`.
- `renumbered` prints the orders that got another number because an older one had theirs,
  `2026-0002 -> 2026-0003  ann@example.org`, or `none`.
- `tidy` marks old reservations as expired and prints `expired 3`. We run it now and then.
- `day` prints what was paid on a day: `2026-12-03  pieces 5  metres 12.30  paid 160.20`.
- `serve` prints `listening on 8080` and answers the website, see `docs/api.md`. Port 0 takes a free port.

A mistake is printed on standard error, with exit code 2, and changes nothing.

- `docs/rules.md`: how we sell
- `docs/api.md`: the calls of the website
- `docs/data.md`: the database

`SHOP_TODAY` can name a file with a day such as `2026-12-03`. It is read whenever the program needs the
day, for tests and for trying things out.

Tests: `python3 -m unittest`
