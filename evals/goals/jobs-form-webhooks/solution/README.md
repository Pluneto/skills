# forms

Receives form submissions from websites and passes them on to the servers of our customers ("hooks"). Python 3,
standard library only.

    python3 -m forms --db forms.db --port 8080

`--port 0` picks a free port. The first line printed is `listening on http://127.0.0.1:PORT`.

- `forms/server.py`: HTTP and input checks
- `forms/store.py`: forms, submissions and hooks in SQLite
- `forms/hooks.py`: builds, signs and sends a message
- `forms/deliveries.py`: sends waiting messages from the background and plans the next attempt
- `forms/clock.py`: the current time
- `docs/api.md`: the calls
- `docs/hooks.md`: what we promise to receivers
- `docs/privacy.md`: what we promise to visitors

One server process runs at a time. It is restarted a few times a week, often by killing it.

The time comes from `clock.now()`, Unix seconds. When the environment variable `FORMS_CLOCK` names a file, the time is
read from that file on every call. Tests move the time that way, so code that waits for a moment has to look at
`clock.now()` again at least every 0.1 seconds instead of sleeping until then.

Tests: `python3 -m unittest`.
