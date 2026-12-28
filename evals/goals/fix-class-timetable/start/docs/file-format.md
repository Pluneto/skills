# timetable.json

    {
      "zone": "Europe/Dublin",
      "courses": [
        {
          "id": "pottery",
          "title": "Pottery",
          "room": "Room 2",
          "start": "2026-09-01T17:00:00Z",
          "minutes": 90,
          "repeat": "weekly",
          "until": "2026-12-15",
          "count": null,
          "cancelled": ["2026-09-15T17:00:00Z"],
          "moved": {"2026-09-22": "2026-09-24T18:00:00Z"}
        }
      ]
    }

- `zone`: the centre's time zone. Files from before 2024 have none, they are all from
  the Dublin branch.
- `start`: the first meeting, in UTC.
- `repeat`, `until`, `count`, `cancelled` and `moved` may be missing or null.
- `cancelled`: one entry per cancelled day. The date is the day that was typed. The time
  is only there because the door display wants a full timestamp, it carries no meaning
  and may be out of date when a course was changed later.
- `moved`: from the day in the regular series to the new start, in UTC.

The door display reads this file every minute. Do not rename, add or remove keys.
