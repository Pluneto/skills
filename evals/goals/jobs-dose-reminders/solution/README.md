# doses

Reminders to take medicine. Python 3, standard library only.

    python3 -m doses --data DIR add ann "Blue pill" --at 2026-03-01T08:00
    python3 -m doses --data DIR tick

Cron starts `tick` every minute. It writes the reminders that are due to `DIR/outbox.jsonl`, and another program turns
those lines into messages.

| Command | What it does |
|---|---|
| `add PERSON TEXT --at 2026-03-01T08:00` | adds a one-time reminder, in UTC, and prints its id |
| `add PERSON TEXT --at 08:00 --every WHEN` | adds a repeating reminder on the clock of the person. `WHEN` is `day`, weekdays like `mon,thu`, or `month:31` (the last day in shorter months) |
| `zone PERSON ZONE` | sets the time zone of a person, like `Europe/Paris`. Without it: UTC |
| `pause ID`, `resume ID` | stops and restarts a repeating reminder |
| `next ID --count N` | the coming times of a repeating reminder, on the clock of the person |
| `list` | one line per reminder, by id, with tabs in between: id, person, time, text, state (`waiting` or `sent`; `active` or `paused` when it repeats) |
| `remove ID` | removes a reminder |
| `tick` | sends what is due. A one-time reminder is always sent, however late. Of a repeating one only the last missed time is sent, at most 3 hours late |

A line in the outbox is a JSON object: `{"reminder": id, "person", "text", "due", "sent_at"}`, with times in UTC like
`2026-03-01T08:00:00Z`. `due` is the moment it was planned for.

Exit codes: 0 is fine, 1 is an unknown reminder, 2 is wrong use. Messages about problems go to the error output.

`--now 2026-03-01T08:00:00Z` before the command makes it act as if that is the time. Tests use it. It works for every
command.

A repeating reminder is sent at most once per calendar date of the person, also when the zone changes. A time that the
clocks skip is due at the jump; a time that comes twice counts the first time.

## Data

`DIR/reminders.json` is `{"reminders": [...], "zones": {...}}`. Installations from before version 2 have only the list, without the
object around it, and their reminders have no `sent` until they are sent. Both are read; the new form is written.
Families copy this file around, so whatever we add has to stay readable JSON in this file.

- `doses/__main__.py`: the command line
- `doses/book.py`: reads and writes the reminders
- `doses/schedule.py`: when a repeating reminder is due
- `doses/times.py`: times to text and back

Tests: `python3 -m unittest`.
