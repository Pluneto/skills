# fieldnotes

Notebooks for people who work outside, as a small HTTP server. Python 3, standard library only.

    python3 -m fieldnotes --db fieldnotes.db --users users.json --port 8080 --max-pages 500

`--port 0` picks a free port. The first line printed is `listening on http://127.0.0.1:PORT`. `users.json` maps
access tokens to user names: `{"token-1": "ann"}`. User names are lower case.

- `fieldnotes/server.py`: HTTP and input checks
- `fieldnotes/notes.py`: notebooks and pages in SQLite
- `fieldnotes/cache.py`: remembers GET answers per user, because the phones ask for `/recent` every few seconds.
  Any change forgets all answers, because notebooks are shared
- `docs/api.md`: the calls
- `docs/access.md`: who sees what

Tests: `python3 -m unittest`.
