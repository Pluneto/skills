# mailer

Sends the newsletter of a small publisher. Everything is in one SQLite file.

    python3 -m mailer DB subscribe EMAIL [--name NAME]
    python3 -m mailer DB unsubscribe EMAIL
    python3 -m mailer DB bounce EMAIL
    python3 -m mailer DB import FILE
    python3 -m mailer DB reader EMAIL
    python3 -m mailer DB newsletter SUBJECT FILE [--at "2026-11-03 09:00"]
    python3 -m mailer DB work
    python3 -m mailer DB status ID
    python3 -m mailer DB failures ID
    python3 -m mailer DB retry ID
    python3 -m mailer DB report ID
    python3 -m mailer DB day 2026-11-03
    python3 -m mailer DB month 2026-11

- The website calls `subscribe` and `unsubscribe`, the mail server calls `bounce` when a mail
  comes back.
- `import` takes in the readers of a CSV file with the columns `email` and `name`, from fairs and
  shops. It prints `imported 12, left out 3`.
- `reader` tells what we know about a reader:
  `ann@example.org  active  since 2024-03-01  received 12`. The second word is `active`, `gone` (unsubscribed)
  or `blocked`; who is both is `gone`. The address is printed as it was typed.
- `newsletter` puts one mail for each reader into the queue and prints `7 queued for 212`, which
  is the number of the newsletter and the number of readers.
- `work` sends what is due. A timer starts it every minute, also when the run before is still
  busy. It prints `sent 200, waiting 12, failed 0`: what this run sent, what is still waiting in
  the queue, and what failed for good in this run.
- `status` prints `7  Autumn news  sent 200  waiting 12  failed 3  skipped 2  running`. The last word
  is `planned`, `running` or `finished`.
- `failures` prints a line `ann@example.org  refused (69)` for each mail that failed.
- `retry` puts the failed mails of a newsletter back into the queue and prints `queued 3 of 5`, where 5 had
  failed. Mails that were interrupted stay as they are, and so do mails to readers who are gone, blocked or have the
  newsletter already. The exit code is 1 when nothing was queued, and 3 when there is no such newsletter.
- `report` prints a JSON object for the program of the advertisers:
  - `issue`: `"N-0007"`
  - `planned`: `"05.11.2026 09:00"`, or `""`
  - `first`, `last`: the first and the last handover, `"2026-11-05T09:00:00+01:00"`, or null
  - `readers`: the number of different readers, `delivered`: the percentage who got it, `97.5`
  - `days`: the mails handed over on each day, `{"2026-11-05": 500}`
  - `skipped`: `{"unsubscribed": 2, "blocked": 0, "twice": 1}`
  - `failed`: `[{"email": "ann@example.org", "reason": "gave up"}]`, sorted by address
  - `complete`: `"yes"` or `"no"`
- `day` prints how many mails were handed over on a day: `2026-11-03  412 of 500`.
- `month` lists the newsletters that go out in a month, a line such as
  `7  2026-11-03 09:00  Autumn news  sent 200  failed 3` for each: the time is the planned one, or else the time at
  which it was made.

A mistake is printed on standard error, with exit code 2.

- `docs/rules.md`: who gets what, and when
- `docs/data.md`: the database

## Gateway

Mails are handed over to the program in `MAILER_GATEWAY`. It is started for each mail with the
address as the only argument and the mail on standard input. Exit code 0 means accepted, 75 means
try again later, everything else means refused.

`MAILER_CLOCK` can name a file with a time such as `2026-11-03T14:05:00Z`. It is read whenever the
program needs the time, for tests and for trying things out.

Tests: `python3 -m unittest`
