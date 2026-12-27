# counters

Collects the readings of bicycle counters next to the road and shows totals per hour and day. Python 3, standard
library only.

    python3 -m counters serve --db counters.db --port 8080

`--port 0` picks a free port. The first line printed is `listening on http://127.0.0.1:PORT`.

An upload stores its readings and changes the hourly numbers in one transaction. A reading that comes again replaces the
one we had. A thread in the server deletes readings that are too old, but not in the 14 days in which
the device can still correct them. The website only looks at the hourly numbers.

    python3 -m counters repair --db counters.db

corrects hourly numbers with the readings we still have. It can run while the server is up.

- `counters/__main__.py`: the command line
- `counters/server.py`: HTTP and input checks
- `counters/store.py`: counters, readings and hourly numbers in SQLite
- `counters/roller.py`: the thread that deletes old readings
- `counters/times.py`: times to text and back, and the current time
- `docs/api.md`: the calls
- `docs/devices.md`: how the devices behave
- `docs/retention.md`: how long we keep what

The current time comes from `times.now()`, Unix seconds. When the environment variable `COUNTERS_CLOCK` names a file,
the time is read from that file on every call; tests use this.

Tests: `python3 -m unittest`.
