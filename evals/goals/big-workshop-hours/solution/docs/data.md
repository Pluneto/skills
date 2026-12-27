# The data folder

All files are UTF-8. JSON files are replaced in one go. Keys we don't know are kept.

`people.json`, a list:

```json
{"name": "Ada", "badge": "0042", "rates": [{"from": "2025-01-01", "cents": 4500}]}
```

A badge is text: `0042` and `42` are different badges. Until 2024 a person had only `"rate": 45.5` in euros instead
of `rates`, and no `badge`.

`jobs.json`, by code:

```json
{"B12": {"title": "Oven door", "customer": "Café Blau", "budget": 630, "rate": null, "closed": null}}
```

`budget` is in minutes. Until 2024 it was `"budget_hours": 10.5`. An internal job has `"internal": true`; until 2024
it was a job whose customer was `-`.

`hours.jsonl`, one entry per line:

```json
{"id": 17, "who": "Ada", "job": "B12", "day": "2026-03-02", "minutes": 90, "note": "hinges"}
```

Until 2024 the lines were `{"who": "Ada", "job": "B12", "date": "02.03.2024", "hours": 1.5}`. An entry without `id`
has the number of its line as id. The first change of the file writes all lines in the new form.
Numbers of entries are not used again: `next.txt` has the next one. It is missing in old folders.

`stamps.json` has every stamp of the clock that was imported, as badge and in time. `locked.json` has the report of
each locked month as it was when it was locked.

`journal.txt` tells the tax office who did what. Every command that changed something adds one line: the day, two
spaces, and the command as it was typed. Commands that were refused, that only show something, or that had nothing
to do add no line.
