# giftcards

Gift cards for a group of shops: one server, many tills. Python 3, standard library only.

    python3 -m giftcards --db giftcards.db --shops shops.json --port 8080

`--port 0` picks a free port. The first line printed is `listening on http://127.0.0.1:PORT`.

- `giftcards/server.py`: HTTP, who is calling, input checks
- `giftcards/ledger.py`: cards and entries in SQLite
- `giftcards/clock.py`: the current time
- `docs/api.md`: every call
- `docs/tills.md`: what the different tills send

`shops.json` maps the secret of each shop to its name: `{"s3cret": "harbour"}`.

One server process runs at a time. It gets killed without warning now and then (power, updates), so whatever was
answered has to be on disk.

The time comes from `clock.now()`, Unix seconds. When the environment variable `GIFTCARDS_CLOCK` names a file, the
time is read from that file on every call; tests use this.

Tests: `python3 -m unittest`.
