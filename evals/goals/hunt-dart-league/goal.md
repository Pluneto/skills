People in our dart league have stopped trusting the tables, and I have to answer for them. This is what I was told:

- The Kestrels beat the Otters 5:1 at home last spring. Since they lost to them at home this season, that match is missing in last year's final table, and the Kestrels are last instead of second. The link to last year's match opens the new one. I think somebody deleted it by mistake.
- A captain had typed 1:5 instead of 5:1 and corrected it. The match was right at once, the table only after a restart. We restart the service every night now.
- Jo Hale scored 1503 points with 75 darts and then 320 with 20. That makes 57.57, but the ranking says 54.06 and puts Jo behind somebody with 55.
- A match that began at a quarter past midnight on Saturday 7 March is listed under Friday. It was reported from a phone. My guess is that the phone's clock was wrong.

Please find the real causes and fix them wherever they do harm, not only in these places. `docs/` says how the league counts and what the service and the files promise. Where the program does something else, the docs win.

What matters to me:

- Our data folder has several seasons in it, from phones and from sheets. After the update I start the service and everything has to be right, in the answers and in `matches.json`, without anybody running anything. Nothing that was ever reported may be missing, unless somebody took it back.
- Some people noticed a lost result and reported it again. It counts once, with what was reported last.
- Links such as `/matches/kestrels-otters` are on posters. They have to keep working and show the newest match of the Kestrels at home against the Otters. New ids can look as you like.
- Addresses, answers, commands and files keep their form, apart from what follows.

Small things the phones are waiting for: every match gets the key `corrected` with the day of its last correction in our time zone, such as `"2026-03-08"`, or null. If a match is there already, the 409 also has its `id`, next to `error`. And `import` says at the end how it went: `imported 3, refused 1`.

The newspaper wants the table as it stood at the end of a day, with the results as we know them now:

- `GET /table?season=2026&until=2026-03-08` counts the matches up to and including that day. Next to `season` and `rows` it has `until`, that day, and `open`, the number of matches of the season that hadn't been played by then.
- A day that can't be read is a 422 with the error `until must be a day such as 2026-03-08`, one outside the season a 422 with `2026-08-01 is not in season 2026`.
- `GET /table.csv` with the same `season` and `until` is for their layout program. The first line is `place;team;matches;points;legs;average`, the others are like `1;Kestrels;4;6;14:6;61,30`, always with two decimals. The type is `text/csv; charset=utf-8`, and it is offered for download as `table-2026-03-08.csv`.
- `python3 -m league table --data data --season 2026 --until 2026-03-08` prints `Season 2026, up to 8 March 2026`, then the table as always, then `open: 3`.

Add tests for the causes you find, and describe what is new in the README and in `docs/api.md`.
