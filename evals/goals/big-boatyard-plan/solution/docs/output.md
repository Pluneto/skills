# What is printed

A job for several people has all names in the order of the `crew` list: `Ada, Ben`.

## plan

    Mon 2 Mar  08-14  Ada  sand-7  Sand the hull (Merle)
    Mon 2 Mar  14-16  Ada  coat-7  First coat (Merle)
    Tue 3 Mar  08-16  Ada  coat-7  First coat (Merle)

- One line for every stretch of work without a break, two spaces between the columns.
- In the order of time; what starts at the same time is in the order of the `crew` list.

With `--json`:

```json
{"from": "2026-03-02",
 "jobs": [{"id": "sand-7", "who": "Ada", "parts": [{"day": "2026-03-02", "from": 8, "to": 14}]}]}
```

- Jobs are in the order in which they were planned.
- The screen on the wall reads exactly these keys. `who` is always text. `from` has the hour if `--from` had one: `2026-03-04 11`.

## late

    coat-7: due Mon 2 Mar, ends Tue 3 Mar

In the order in which the jobs end, then by `id`. Nothing is printed when nothing is late.

## load

    Ada  week 10  16 of 40
    Ben  week 10  0 of 40

- One line per person and week, first by week, then in the order of the `crew` list. Weeks are calendar weeks; the first one is the week of `--from`.
- The second number is how many hours the person is there in that week, the whole week, also before `--from`.

## boats

    Anholt: done
    Merle: ready Fri 6 Mar 14:00

In alphabetical order. A boat is ready when all its jobs are over and dry.
