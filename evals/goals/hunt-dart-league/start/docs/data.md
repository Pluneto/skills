# The data folder

| File | What |
|---|---|
| `league.json` | name, time zone and teams |
| `journal.jsonl` | everything that was accepted, one line each, in the order in which it came |
| `matches.json` | all matches as they are now: `{"matches": {"<id>": {...}}}`. The screen in the clubhouse reads it |

A line of the journal:

```json
{"at": "2026-03-06T23:04:10+00:00", "by": "http", "do": "report", "id": "kestrels-otters", "match": {"home": "kestrels", "away": "otters", "played": "...", "legs": [5, 1], "players": []}}
```

- `do` is `report`, `correct` or `delete`. `by` is `http` or `import`. `id` is the match that had this id at that moment.
- The journal is the truth, and lines in it are never changed or removed. `matches.json` is made from it and can be thrown away at any time.
- The service and `import` can run at the same time. Neither may lose what the other one stored.

## Sheets

    played;home;away;legs;player;team;points;darts
    2026-03-06 20:00;kestrels;otters;5:1;Jo Hale;kestrels;1503;75
    2026-03-06 20:00;kestrels;otters;5:1;Ana Reis;otters;1220;78

- One line for each player. Lines with the same `played`, `home` and `away` are one match.
- `played` is what the clock in the pub said.
- The same rules as in the service apply. A match that is refused is reported as `SHEET:LINE: message` with its first line, and the others are imported.
