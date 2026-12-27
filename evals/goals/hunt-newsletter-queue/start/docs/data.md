# The database

    settings      name, value                 zone, limit
    subscribers   id, email, name, joined
    unsubscribed  email, at
    bounces       email, at
    newsletters   id, subject, body, created, planned, finished
    messages      id, newsletter, subscriber, state, tries, due, reason
    handovers     id, message, at, result

- All times are UTC, written as `2026-11-03T14:05:00Z`.
- `email` is written as it came in. Names are missing for everybody who joined before 2024.
- `planned` is the time from `--at`, or null. `finished` is the time at which it was finished, or null.
- `state` is `waiting`, `sent`, `failed` or `skipped`. `due` is the time of the next try, or null when it was
  not tried yet.
- `handovers` has a row for each mail that was given to the gateway, `result` is its exit code.

The website reads `subscribers` and `unsubscribed` for its own pages. Columns may be added to tables, but the
ones above keep their names and meaning.
