# hall

The booking site of a village hall. Volunteers use it on the office computer and on their phones.

    python3 -m hall --data data --port 8000
    python3 -m hall.bill --data data 2026-03
    python3 -m unittest

`hall.app.make_app(folder)` returns the WSGI application. `HALL_TODAY=2026-03-01` in the environment replaces today's date, which the tests use.

## Pages

| Path | What |
|---|---|
| `GET /` | all bookings from today on, by day; `?day=2026-03-07` shows one day, also a past one |
| `GET /book`, `POST /book` | the booking form: `room`, `date`, `start`, `end`, `name`, `email`, and optionally `weeks` (1 to 12) to book that many weeks in a row, all or nothing |
| `GET /bookings/<id>` | one booking, also when it is cancelled |
| `GET`, `POST /bookings/<id>/edit` | change a booking; 409 if someone else changed it since the form was opened |
| `GET`, `POST /bookings/<id>/cancel` | confirm and cancel |
| `GET /calendar.ics` | every booking that is not cancelled, for calendar apps |

## Booking rules

- Rooms are `main`, `lounge` and `kitchen`. Times are on the quarter hour, between 08:00 and 23:00.
- The main hall needs 15 minutes between two bookings for cleaning. The other rooms need no gap.
- Nobody can book a day in the past, a day in `closed.json`, or a day more than 365 days ahead.
- A booking whose day has passed can't be changed or cancelled, and a cancelled one can't be changed. A cancelled booking does not block the room and is not billed.

## How pages behave

- GET never changes anything. A POST that worked answers 303. An unknown booking is a 404.
- A form with mistakes comes back with status 422 and everything the person typed still in it. The title starts with `Error: `. A box with `role="alert"` at the top lists each mistake as a link to its field, and the field has `aria-invalid="true"` and an `aria-describedby` that points to its message.
- Every field has a visible label. Everything works with the keyboard alone and without JavaScript.
- People see dates as `Sat 7 Mar 2026`, never as `2026-03-07`.

## The data folder

`bookings.json` holds `{"next": 12, "bookings": [...]}`. The site and the bill read it at the same time, and several people use the site at once, so every change happens inside `Store.changing()`, which locks the folder and replaces the file in one step.

- Nothing is ever removed from `bookings.json`. The accountant checks the numbers for gaps. A cancelled booking gets `"cancelled": true`.
- The treasurer adds keys of their own to records by hand, such as `"paid": true`. Keep keys the site does not know.
- Records from before 2025 have `"time": "18:00-20:00"` instead of `start` and `end`, and no `email`. They are read as they are and are not rewritten just because another booking changed.

`closed.json`, if it is there, is a list of dates: `["2026-12-25"]`.
