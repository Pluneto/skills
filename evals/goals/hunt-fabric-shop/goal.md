We sell fabric from the roll, at the till and now also on our website, and keep having quarrels with customers:

1. The website refuses 2.3 metres and says that it has to be steps of 10 cm. 2.4 is no problem. A roll of 32.30 is in the list as 32.29.
2. Mr Dahl ordered 4 metres of blue linen on the website, and we had two rolls with 2.50 on them. A piece is from one roll.
3. The till sold the last velvet while it was reserved for somebody who came an hour later.
4. Two customers had the same order number, and one went home with the fabric of the other. When we cancelled it, both orders were gone.
5. In December I entered the prices for January, and people paid them from that minute on.
6. The website says that the green wool is sold out. All of it is reserved, but for people who should have come three weeks ago.

I think that 2 and 3 happen because the website and the till are busy at the same moment, which they are, so that has to be safe as well. Please find the real causes and fix them wherever they do harm, not only where I saw it. `docs/rules.md`, `docs/api.md` and `docs/data.md` say how it should be, also where the program does something else.

The database has to work as it is, without a repair command:

- Everything we measure is in steps of 10 cm. Correct the rolls to the nearest step.
- Where orders have the same number, the oldest one keeps it. Each of the others gets the number after the highest one of its year. I have to call these people: `python3 -m shop DB renumbered` prints `2026-0002 -> 2026-0003  ann@example.org` for each of their orders, or `none`. Leave out sales at the till.
- Some reservations are for a piece that is not on its roll any more. `pickup` then takes it from another roll where it is free, by the usual rule. If there is none, it refuses and the reservation stays.
- What people have paid stays as it is.

And people want to change their order, at the till with `python3 -m shop DB change NUMBER LINE METRES` and on the website with `PATCH /orders/NUMBER` and `{"line": 1, "metres": 2.3}`. The first line is 1. The piece gets the new length by the usual rule, and what was reserved for the old one counts as free. The price for a metre, the last day and the other lines stay. It works as long as the order can be picked up, and a refusal changes nothing.

- The till prints `changed 2026-0031 line 1: 4.00 -> 2.30 m, 29.79`, with the new total. When no roll is long enough the exit code is 3, then the till offers something else. Other refusals keep 2.
- The website gets 200 with `{"order": {...}, "difference": "-22.01"}`. The difference of the total is a text with its sign, `"+5.00"`, or `"0.00"`.
- A line that does not exist answers 404 `no_line`.
- `not_enough` gets the longest piece that this line could have: `{"error": "not_enough", "longest": 3.5}`.
- In `open`, a changed order ends with two spaces and `changed`.

The website needs more about an order, in every answer with one:

- `days_left`: a number, 0 on the last day, and null when it can't be picked up any more
- `cancelled`: the day as `"2026-12-05"`, or null. A cancelled order stays in the database.
- `changes`: the oldest first, `[{"day": "2026-12-04", "line": 1, "from": "4.00 m", "to": "2.30 m"}]`

Everything else keeps its form. Please add tests for what you find, and bring the docs up to date.
