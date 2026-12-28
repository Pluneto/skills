Parents phone us all day about full courses. Let the server handle waiting lists, moves and lessons that don't take place.

**Waiting list.** A full course no longer refuses a child.

- `POST /enrolments` then answers 202 with an enrolment of status `waiting`. It costs nothing. The other refusals stay, except `clash`, which only matters once there is a place. A child that waits or has an offer counts as being in the course for `already_in`. A child can wait for 3 courses at most, else 409 `too_many_waiting`.
- A waiting enrolment has `position`, 1 for the next in line.
- When a place comes free, the next in line gets an offer: status `offered`, with `offer_until` 48 hours later. The place is kept for them, so it doesn't count as `free`.
- `POST /enrolments/{id}/accept` makes it `active` and charges the lessons still to come. The rules for a place are checked at that moment; a refusal leaves the offer as it is. Without an offer: 409 `not_offered`.
- From `offer_until` on the offer is `expired`, and the next in line has one from that same moment.
- `DELETE /enrolments/{id}` also works while waiting or with an offer, and then no money moves.
- A course that is over makes no offers.

**Places.** The office can `PATCH /courses/{id}` with `places`. More places give offers at once. Fewer places than children in the course plus offers: 409 `places_taken`.

**Moving.** `POST /enrolments/{id}/move` with `course` takes an active child to another course in one step.

- The family gets the lessons to come of the old course back and pays those of the new one, as two lines in the account.
- It answers 200 with the new enrolment. The old one is `moved`.
- The rules for a place count, but the old course can't cause a `clash`. A full course refuses with `full`; a move never ends on a waiting list.
- The old place goes to the next in line.

**Cancelled lessons.** `POST /courses/{id}/cancelled` with `date` and `reason`, office only, answers 201 with the course.

- The family of every child in the course gets the price of that lesson back, as a line of kind `credit` with the text `No lesson 2026-03-11: Pool closed`.
- From then on it isn't a lesson to come any more, for any rule.
- A day without a lesson of this course: 422 `invalid_date`. A lesson that has begun: 409 `too_late`. A second time: 409 `already_cancelled`.

**Unpaid bills.** A family that owes more than 100.00 can't get a place. Enrolling, accepting and moving answer 409 `pay_first`, after all other refusals. It can still wait. The office can always do it.

**What we see.**

- A course also has `waiting`, the number of children waiting, and `cancelled`, a list of `{"date", "reason"}` by date.
- The register also has `waiting`, in order: `[{"position", "child", "name", "family"}]`.
- `GET /families/{id}/lessons?from=2026-03-01&to=2026-03-31` gives `{"lessons": [{"date", "time", "child", "course", "cancelled"}]}` for the active courses of the family's children, both days included, by date, time and child. `child` and `course` are ids, `cancelled` is true or false. A `to` before `from`, or more than 62 days in all: 422 `invalid_to`.
- New actions in the log: `wait`, `offer`, `accept`, `decline` (deleting an offer), `expire`, `set_places`, `move` on the new enrolment and `cancel_lesson` on the course. What happens by itself is done by `system`, at the moment it happened, not when somebody looked.

Old databases have to keep working, and docs/ has the rules that hold for all of this. Add tests and update the docs. Standard library only.
