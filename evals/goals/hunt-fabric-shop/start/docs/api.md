# The calls of the website

Bodies and answers are JSON. Lengths are metres and prices are amounts, both as numbers: `2.3`, `12.95`.

`GET /fabrics` answers 200 with a list, sorted by code:

    [{"code": "linen-blue", "name": "Linen, blue", "price": 12.95, "longest": 8.0}]

`price` is the price of today. `longest` is the longest piece that somebody can order now, the website shows
it next to the field for the length. Without stock it is 0.

`POST /orders` with `{"email": "ann@example.org", "lines": [{"fabric": "linen-blue", "metres": 2.3}]}` reserves and
answers 201 with the order:

    {"number": "2026-0031", "email": "ann@example.org", "state": "reserved", "until": "2026-12-17", "total": 29.79,
     "lines": [{"fabric": "linen-blue", "metres": 2.3, "price": 29.79}]}

- 400 `bad_request`: something is missing or wrong
- 400 `bad_length`: not in steps of 10 cm, or under 30 cm
- 404 `no_fabric`: there is no such fabric
- 409 `not_enough`: a piece is not there

`GET /orders/NUMBER` answers 200 with the order. `state` is `reserved`, `sold`, `cancelled` or `expired`.

`DELETE /orders/NUMBER` cancels a reservation and answers 204. An order that is not reserved any more answers
409 `not_reserved`.

An unknown number answers 404 `no_order`. Every refusal is `{"error": "..."}` with one of these words.
