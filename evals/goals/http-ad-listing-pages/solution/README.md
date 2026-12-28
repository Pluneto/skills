# market

Second-hand ads. The apps scroll through lists of ads that this server sends page by page. Python 3, standard library
only.

    python3 -m market --db market.db --port 8080

`--port 0` picks a free port. The first line printed is `listening on http://127.0.0.1:PORT`.

- `market/server.py`: HTTP, query and body checks
- `market/ads.py`: the ads in SQLite
- `market/walks.py`: remembers which ads a scrolling buyer still has to see
- `market/clock.py`: the current time
- `docs/api.md`: the calls
- `docs/listing.md`: the rules for every list of ads

The time comes from `clock.now()`, Unix seconds. When the environment variable `MARKET_CLOCK` names a file, the time is
read from that file on every call; tests use this.

Tests: `python3 -m unittest`.
