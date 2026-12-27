At our last on-sale the 200-seat studio ended up with 213 sold seats, and people also complain that the seats are gone by the time they have typed in their card number. Please make the box office safe for busy on-sales and add holds.

- `POST /shows/{id}/holds` with `email` and `quantity` sets seats aside for 10 minutes and answers 201 with `id`, `show_id`, `email`, `quantity`, `expires_at` and `status` (`held`). From the moment in `expires_at` on, the hold is worth nothing and its seats are back on sale.
- `POST /holds/{id}/confirm` turns a hold into a normal paid order and answers 201 with that order. Phones resend this request a lot: confirming again answers 200 with the same order. An expired hold answers 410 `hold_expired`, even when there are still seats.
- `DELETE /holds/{id}` gives the seats back and answers 204. After that the hold is unknown. A confirmed hold can't be deleted: 409 `already_confirmed`.
- People pay the price that applied when they took the hold.
- One email address can have at most 6 seats per show, holds and orders together, else 409 `limit_reached`. If a request breaks this and there are too few seats as well, answer `limit_reached`.
- Shows get a `held` number next to `sold` and `available`.
- Whatever arrives at the same time, never sell or set aside more seats than there are.

Keep the existing calls working for the website, and our existing database file has to keep working. Standard library only, with tests.
