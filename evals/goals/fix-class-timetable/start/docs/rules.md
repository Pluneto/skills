# How meetings are worked out

## The series

A course starts with one meeting and may repeat daily, weekly or monthly. It is the
clock on the wall that counts: a course that starts at 18:00 meets at 18:00 all year.

- A monthly course meets on the same day of the month. A month that does not have that
  day has no meeting.
- `until` is the last day on which the course can meet.
- `count` is the number of meetings in the series. Cancelled meetings count, because
  they were paid for. A month without a meeting does not.
- On the night the clocks go forward, a meeting that would start in the hour that does
  not exist starts one hour later on the clock. When the clocks go back, a time that
  happens twice means the first one.

## Length

`minutes` is real time, what a stopwatch would show. Teachers are paid by it, also for
the night shift in the darkroom on the weekend the clocks change.

## Moved and cancelled meetings

- `move` takes the day the meeting has in the regular series. The meeting then belongs
  to the day it was moved to, also when that day is weeks earlier or later.
- `cancel` and `restore` take the day people see in the agenda. For a moved meeting
  that is the new day.

## Days

A meeting belongs to the day on which it starts, on the centre's own calendar.

## Clashes

Two meetings clash when they are in the same room and one starts before the other has
ended. Back to back is fine. Cancelled meetings do not clash with anything.

## Calendar file

Each meeting keeps the same `UID` for ever: the course id and the number of the meeting
in the series, counting cancelled ones. Phones use it to replace a meeting that was
moved. Times in the calendar file are in UTC.
