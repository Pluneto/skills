Three things the committee wants on our booking site:

- Change a booking. `/bookings/<id>/edit` shows the booking form filled in. Sending it checks the same things as a new booking and saves. If someone else changed the booking after the form was opened, don't save: answer 409 and show the form again with what was typed and a note that the booking has changed, so they can send it again if they still want to.
- Cancel a booking. `/bookings/<id>/cancel` shows which booking it is and asks for confirmation; sending that form cancels it. A cancelled booking frees the room and is gone from the lists, the calendar file and the bill. Its own page stays and says it is cancelled. Pressing the button twice does no harm.
- Book weekly. The new booking form gets an optional field `weeks`, 1 to 12, where empty means 1: the same room and time for that many weeks in a row. It is all or nothing. If any of the dates can't be booked, book none of them and name every date that can't.

A booking whose day has passed can't be changed or cancelled any more, and a cancelled one can't be changed: answer 409. A booking's page links to edit and cancel when they are possible.

We keep using our existing data folder, which goes back to 2023. Please add tests for the new parts and bring the README up to date.
