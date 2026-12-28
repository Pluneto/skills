# The database

    fabrics   code, name
    prices    id, fabric, day, cents
    rolls     id, fabric, cm, removed
    orders    id, number, email, day, state, closed, old_number, cancelled
    pieces    id, order_id, fabric, roll, cm, paid
    changes   id, order_id, day, line, old_cm, new_cm

- `prices` has a row for each price that was entered: from `day` on a metre costs `cents`.
- `cm` of a roll is what is really on it, reserved pieces included. A roll that is used up stays with 0.
- `removed` is 1 for a roll that was taken out.
- `day` of an order is the day on which it was made, `closed` the day on which it was sold or picked up.
- `old_number` is the number that an order had before an older one with the same number kept it.
- `cancelled` is the day on which it was cancelled.
- `changes` has a row for each time that a piece got another length.
- `state` is `reserved`, `sold`, `cancelled` or `expired`. A sale at the till is `sold` at once and has no email.
  A cancelled order stays. A reservation that is over can still be `reserved` until `tidy` has run.
- `paid` is what was paid for the piece in cents, or null as long as it is not paid.

`user_version` of the file is 1. An older file is corrected when it is opened: rolls to steps of 10 cm, and orders with
the number of an older order get a new one.

The bookkeeper reads `orders` and `pieces`. Columns may be added, but the ones above keep their names and
meaning.
