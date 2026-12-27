Our reminders for medicines happen once, in UTC. Families want them every day, at the time on their own clock, also when they travel. Please add:

- `zone PERSON ZONE`, for example `Europe/Paris`. A zone that doesn't exist is wrong use. People without one use UTC.
- `add PERSON TEXT --at HH:MM --every WHEN`, on the person's clock. `WHEN` is `day`, weekdays like `mon,thu`, or `month:31`; a month that is too short uses its last day.
- When clocks go forward and skip the time, the reminder is due at the moment of the jump. When a time happens twice, only the first counts.
- After `zone` changes, reminders follow the new clock. One reminder is never sent twice for the same calendar date on the person's clock.
- `pause ID` and `resume ID`. What was due before a reminder was added, resumed or moved to another zone isn't sent afterwards.
- The computer is sometimes off. `tick` then sends only the last missed one of each repeating reminder, and only if it is at most 3 hours late.
- `next ID --count N` (default 1) prints the coming times, one per line, like `2026-03-01T08:00+01:00`.
- `list` shows repeating reminders with `WHEN HH:MM` as time and `active` or `paused` as state.

Cron can start a `tick` while another one or an `add` is still busy; nothing may be sent twice or lost. One-time reminders and files we already have keep working the way they do. Standard library only, with tests.
