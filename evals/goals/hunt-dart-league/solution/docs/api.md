# The service

All answers are JSON. Wrong input is a 422 and unknown things are a 404, both as `{"error": "..."}`, and nothing is stored.

| Address | What |
|---|---|
| `GET /table?season=2026` | `{"season": 2026, "rows": [...]}`, each row with `rank`, `team`, `name`, `played`, `won`, `drawn`, `lost`, `legs` such as `"14:6"`, `points` and `average` |
| `GET /table?season=2026&until=2026-03-08` | the same for the matches up to and including that day, with the results as they are known now, and with `until` and `open`, the number of matches that hadn't been played by then. A day outside the season is a 422 |
| `GET /table.csv?season=2026&until=2026-03-08` | the same as `text/csv` for the newspaper: `place;team;matches;points;legs;average` |
| `GET /players?season=2026` | `{"season": 2026, "players": [...]}`, each with `rank`, `name`, `team`, `darts` and `average` |
| `GET /days/2026-03-06` | `{"day": "2026-03-06", "matches": [...]}`, in the order in which they started |
| `POST /matches` | reports a match, 201 with the match |
| `GET /matches/<id>` | one match |
| `PUT /matches/<id>` | corrects `legs` and `players`, 200 with the match |
| `DELETE /matches/<id>` | takes a match back, 204; it can be reported again |
| `PUT /teams/<team>` | `{"name": "Red Kestrels"}` gives a team a new name, 200; the key `team` stays |

A match is reported like this:

```json
{"home": "kestrels", "away": "otters", "played": "2026-03-06T20:00:00+01:00", "legs": [5, 1],
 "players": [{"name": "Jo Hale", "team": "kestrels", "points": 1503, "darts": 75}]}
```

- `played` needs an offset. Many phones send `Z`. It is given back as it was sent.
- Answers add `id`, `season`, `day` and `corrected`, the day of the last correction or null. The service makes up the `id`. Two matches never have the same one, and it doesn't change.
- Reporting a match that is there already is a 409 with its `id`, and nothing changes.
- An answer is always what is stored at that moment, no matter who stored it and how.
- `/table` and `/players` have an `ETag`. Phones send it back in `If-None-Match` and get a 304 if the answer is still the same. The same `ETag` means the same answer.
