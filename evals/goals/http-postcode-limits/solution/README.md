# postcodes

Looks up the town for a Dutch postcode, for paying customers. Python 3, standard library only.

    python3 -m postcodes --db usage.db --customers customers.json --port 8080

`--port 0` picks a free port. The first line printed is `listening on http://127.0.0.1:PORT`. One process runs at a
time.

- `postcodes/server.py`: HTTP and input checks
- `postcodes/customers.py`: reads `customers.json`, finds the customer for a key
- `postcodes/usage.py`: counts lookups per customer in SQLite and enforces the limits
- `postcodes/towns.py`: the postcode table
- `postcodes/clock.py`: the current time
- `docs/api.md`: the calls
- `docs/billing.md`: what costs money

`clock.now()` gives the time in Unix seconds, with fractions. When the environment variable `POSTCODES_CLOCK` names a
file, the time is read from that file on every call; tests use this.

## customers.json

    {
      "acme": {"keys": ["k-acme-web", "k-acme-shop"], "per_minute": 60, "per_day": 5000},
      "tiny": {"keys": ["k-tiny"]}
    }

`per_minute` and `per_day` limit the billed lookups of the customer in any 60 seconds and in a billing day. Missing or
`null` means no limit.

Tests: `python3 -m unittest`.
