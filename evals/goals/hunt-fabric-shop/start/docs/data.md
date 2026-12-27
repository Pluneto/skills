# The database

    fabrics   code, name
    prices    id, fabric, day, cents
    rolls     id, fabric, cm
    orders    id, number, email, day, state, closed
    pieces    id, order_id, fabric, roll, cm, paid

- `prices` has a row for each price that was entered: from `day` on a metre costs `cents`.
- `cm` of a roll is what is really on it, reserved pieces included. A roll that is used up stays with 0.
- `day` of an order is the day on which it was made, `closed` the day on which it was sold or picked up.
- `state` is `reserved`, `sold`, `cancelled` or `expired`. A sale at the till is `sold` at once and has no email.
- `paid` is what was paid for the piece in cents, or null as long as it is not paid.

The bookkeeper reads `orders` and `pieces`. Columns may be added, but the ones above keep their names and
meaning.
