# The calls of the website

Bodies and answers are JSON. Lengths are metres and prices are amounts, both as numbers: `2.3`, `12.95`.

`GET /fabrics` answers 200 with a list, sorted by code:

    [{"code": "linen-blue", "name": "Linen, blue", "price": 12.95, "longest": 8.0}]

`price` is the price of today. `longest` is the longest piece that somebody can order now, the website shows
it next to the field for the length. Without stock it is 0.

`POST /orders` with `{"email": "ann@example.org", "lines": [{"fabric": "linen-blue", "metres": 2.3}]}` reserves and
answers 201 with the order:

    {"number": "2026-0031", "email": "ann@example.org", "state": "reserved", "until": "2026-12-17", "total": 29.79,
     "lines": [{"fabric": "linen-blue", "metres": 2.3, "price": 29.79}],
     "days_left": 14, "cancelled": null, "changes": []}

`days_left` is 0 on the last day and null when the order can't be picked up. `cancelled` is the day, `"2026-12-05"`, or null.
`changes` has the oldest first: `[{"day": "2026-12-04", "line": 1, "from": "4.00 m", "to": "2.30 m"}]`.

- 400 `bad_request`: something is missing or wrong
- 400 `bad_length`: not in steps of 10 cm, or under 30 cm
- 404 `no_fabric`: there is no such fabric
- 409 `not_enough`: a piece is not there

`GET /orders/NUMBER` answers 200 with the order. `state` is `reserved`, `sold`, `cancelled` or `expired`.

`DELETE /orders/NUMBER` cancels a reservation and answers 204. An order that is not reserved any more answers
409 `not_reserved`.

`PATCH /orders/NUMBER` with `{"line": 1, "metres": 2.3}` gives a line another length and answers 200 with
`{"order": {...}, "difference": "-22.01"}`. The difference of the total has a sign, or is `"0.00"`. It refuses like `POST`, and with
409 `not_reserved` or 404 `no_line`. `not_enough` then has the longest piece that the line could have: `{"error": "not_enough", "longest": 3.5}`.

An unknown number answers 404 `no_order`. Every refusal has `{"error": "..."}` with one of these words.
