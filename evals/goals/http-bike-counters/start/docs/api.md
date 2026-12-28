# API

JSON in, JSON out. Errors look like `{"error": "code"}`: 404 `not_found`, 400 `bad_request`.

| Call | Answer |
|---|---|
| `POST /counters` `{"name", "zone"}` | 201 `{"id", "name", "zone"}`. `zone` is a time zone like `Europe/Amsterdam` |
| `GET /counters/{id}` | 200, the counter |
| `POST /counters/{id}/readings` `{"boot", "readings": [{"seq", "at", "count"}]}` | 202 `{"accepted": N}`, the number of readings in the upload. When one of them is not right, 400 and none of them is stored |
| `GET /counters/{id}/days/2026-03-01` | 200 `{"day", "hours": {"8": 12, "9": 40}, "total": 52}`. Hours without bicycles are left out |
| `GET /counters/{id}/total?from=2026-03-01&to=2026-03-31` | 200 `{"from", "to", "total"}`, both days included |

`seq` is a whole number from 1, `count` a whole number from 0, `at` a UTC time like `2026-03-01T08:15:00Z`. Days and
hours are those of the clock at the counter.
