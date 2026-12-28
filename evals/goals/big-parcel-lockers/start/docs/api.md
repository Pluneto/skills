# The service

Requests and answers are JSON. A mistake gives `{"error": "..."}`. A request that is refused
changes nothing.

## Courier

- `POST /parcels` with `{"size": "S", "name": "Ann", "phone": "+15550100"}`: 201 with
  `{"id": 12, "locker": 7, "code": "482913"}`. Sizes are `S`, `M` and `L`. The customer gets a
  message with the code. 400 `bad size`, `bad name` or `bad phone`, 409 `no free locker`.
- `POST /lockers/7/empty`: the courier has taken out an expired parcel. 200 with
  `{"locker": 7, "parcel": 12}`. 409 `parcel is waiting` when it is not expired yet, and 404
  `nothing in this locker`.

## Door

- `POST /open` with `{"code": "482913"}`: 200 with `{"locker": 7, "parcel": 12, "fee": "0.00"}`,
  and the parcel counts as collected.
- If there is something to pay, the door shows the amount: 402 with `{"error": "fee due", "fee":
  "1.50"}`. After the payment it sends `{"code": "482913", "paid": "1.50"}`. Any other amount than
  the fee gets 402 again.
- 404 `unknown code`, 410 `expired`.
- The doors from the first series send the code as a number, so without zeros in front.

## Office

- `GET /parcels`: `{"parcels": [...]}`, the parcel that arrived first comes first. `?state=waiting`
  shows only one state, `?code=482913` only parcels that have or had this code.
- `GET /parcels/12`: one parcel, or 404 `no such parcel`.
- `GET /lockers`: `{"lockers": [{"number": 7, "size": "M", "free": true}]}` by number. A broken
  locker is not free.

A parcel in an answer:

    {"id": 12, "name": "Ann", "phone": "+15550100", "size": "S", "locker": 7, "code": "482913",
     "state": "waiting", "arrived": "2026-11-03", "days": 5, "fee": "1.00"}

- `state` is `waiting`, `collected`, `expired` or `returned`.
- `arrived` is the day at the wall, `days` the number of the day on which it was collected, or
  today while it is waiting or expired.
- `fee` is what was paid. While the parcel is waiting it is what it would cost today, and `0.00`
  when it is expired or returned.
