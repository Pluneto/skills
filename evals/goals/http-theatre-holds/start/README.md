# boxoffice

Ticket sales for a small theatre. Python 3, standard library only.

    python3 -m boxoffice --db boxoffice.db --port 8080

`--port 0` picks a free port. The first line printed is `listening on http://127.0.0.1:PORT`.

In production two of these processes run behind a proxy, both on the same database file, so that one can be
restarted while the other keeps selling.

| File | What it does |
|---|---|
| `boxoffice/app.py` | HTTP routes, input checks |
| `boxoffice/store.py` | SQLite tables and queries |
| `boxoffice/clock.py` | the current time |
| `docs/api.md` | the HTTP API and the rules that hold for every call |

Tests: `python3 -m unittest`.

## Time

All code asks `clock.now()` for the time (Unix seconds). When the environment variable `BOXOFFICE_CLOCK` names a
file, the time is read from that file on every call. That is how tests move time.
