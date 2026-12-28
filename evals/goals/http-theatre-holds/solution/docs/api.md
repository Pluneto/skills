# HTTP API

Requests and answers are JSON. Times are UTC in the form `2026-03-01T19:30:00Z`. Money is in cents.

## Rules for every call

- Errors look like `{"error": "code"}`.
- An unknown path or id answers 404 `not_found`.
- A body that isn't a JSON object answers 400 `bad_json`.
- `quantity` and `capacity` are whole numbers from 1 to 10000, else 422 `invalid_quantity` or `invalid_capacity`.
  `true` and `2.0` are not whole numbers.
- `email` needs text on both sides of an `@`, else 422 `invalid_email`. Upper and lower case and spaces around an
  address make no difference: ` Ann@x.test` and `ann@x.test` are the same buyer.
- One buyer can have at most 6 seats per show, orders and live holds together: 409 `limit_reached`. This is checked
  before `sold_out`.
- Nothing is sold once a show has started: 409 `sales_closed`.

## Shows

| Call | Answer |
|---|---|
| `POST /shows` with `title`, `starts_at`, `capacity`, `price_cents` | 201, the show |
| `GET /shows` | 200, `{"shows": [...]}` ordered by start |
| `GET /shows/{id}` | 200, the show with `sold`, `held` and `available` |
| `PATCH /shows/{id}` with `capacity` and/or `price_cents` | 200, the show. Capacity can't drop below the seats that are sold or held: 409 `capacity_too_low` |
| `GET /shows/{id}/doorlist` | 200, `{"doorlist": [{"email", "seats"}]}` with one line per buyer, ordered by email, for the people at the door. Only paid seats |

## Orders

| Call | Answer |
|---|---|
| `POST /shows/{id}/orders` with `email`, `quantity` | 201, the order with `id`, `show_id`, `email`, `quantity`, `total_cents`, `status`. Too few seats: 409 `sold_out` |
| `GET /orders/{id}` | 200, the order |
| `DELETE /orders/{id}` | 200, the order with status `cancelled`. Its seats are back on sale |

`status` is `paid` or `cancelled`. Orders made before version 2 have no status in the database and count as paid.
Their email is stored the way the buyer typed it.

## Holds

A hold sets seats aside for 10 minutes, at the price of that moment. From `expires_at` on it is worth nothing.

| Call | Answer |
|---|---|
| `POST /shows/{id}/holds` with `email`, `quantity` | 201, the hold with `id`, `show_id`, `email`, `quantity`, `expires_at`, `status` (`held`). Too few seats: 409 `sold_out` |
| `POST /holds/{id}/confirm` | 201, the paid order. Again: 200, the same order. Too late: 410 `hold_expired` |
| `DELETE /holds/{id}` | 204, the hold is gone. After confirming: 409 `already_confirmed` |
