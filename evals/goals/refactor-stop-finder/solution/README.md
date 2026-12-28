# stops

Finds public transport stops near a point.

    from stops import StopFinder
    finder = StopFinder(stops)
    finder.nearest(53.35, -6.26)
    finder.nearest(53.35, -6.26, limit=10, mode="tram")
    finder.within(53.35, -6.26, 500, mode="tram")

A stop is a dict with `id`, `name`, `lat`, `lon`, `mode` and, where needed, `station`,
`closed` and `replaced_by`. The answer is a list of `Found(id, name, metres)`.

- `add(stop)` adds a stop, or replaces the one with the same id
- `update(id, **fields)` changes some fields, `KeyError` when there is no such stop
- `remove(id)` removes a stop, nothing happens when there is no such stop
- `get(id)` gives a copy of the stop, or `None`

From the command line:

    python3 -m stops FEED.csv nearest LAT LON [--limit N] [--mode MODE]
    python3 -m stops FEED.csv within LAT LON METRES [--mode MODE]
    python3 -m stops FEED.csv batch POINTS.csv

It prints a line per stop, `120 m  S14  Main Street`. `batch` reads the columns `lat` and
`lon` and prints an empty line after each point.

`within` gives everything up to and including a distance, without a limit and with all
platforms of a station. A negative distance is a `ValueError`.

`docs/behaviour.md` has the rules for the answers.

Tests: `python3 -m unittest`
