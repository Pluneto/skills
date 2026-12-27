# timetable

Keeps the course timetable of a community centre in one JSON file.

    python3 -m timetable add ID TITLE ROOM DATE HH:MM MINUTES [--repeat daily|weekly|monthly] [--until DATE] [--count N]
    python3 -m timetable cancel ID DATE
    python3 -m timetable restore ID DATE
    python3 -m timetable move ID DATE NEWDATE HH:MM
    python3 -m timetable agenda DATE
    python3 -m timetable next ID --after DATE
    python3 -m timetable clashes FROM TO
    python3 -m timetable hours ID FROM TO
    python3 -m timetable export FROM TO

The file is `timetable.json` in the current folder, or the path in `TIMETABLE_FILE`.
Dates are `YYYY-MM-DD` and times are 24-hour clock times, both in the centre's own
time zone. `FROM` and `TO` are days and both are included.

Output, one line per meeting:

    agenda    18:00-19:30  Pottery (Room 2)
    next      2026-09-08 18:00
    clashes   2026-09-08 Room 2: Pottery 18:00 / Yoga 19:00
    hours     13.5

`agenda` is sorted by start time, then title. `next` prints `none` when there is no
further meeting. `clashes` shows the day and the start times of the two meetings, the
earlier one first. `export` writes an iCalendar file to standard output.

- `docs/rules.md`: how meetings are worked out
- `docs/file-format.md`: the JSON file, which the door display also reads

Tests: `python3 -m unittest`
