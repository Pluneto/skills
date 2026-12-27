One customer hammered our postcode service last week and everybody else had to wait. `customers.json` has had `per_minute` and `per_day` for years, but nothing looks at them. Please enforce them on `/lookup` and `/batch`.

- `per_minute`: in no stretch of 60 seconds does a customer get more lookups than this. `per_day`: the same for a billing day. We count exactly what we bill, see `docs/billing.md`. A limit that is missing or `null` means no limit.
- Over the limit answers 429 with `rate_limited` for the minute and `daily_limit` for the day; `daily_limit` if it is both. A refused request costs nothing.
- A 429 has a `Retry-After` header in whole seconds. A client that waits that long and does nothing else gets through with the same request, and it isn't longer than it has to be.
- A batch goes through completely or not at all. A batch that could never fit within a limit answers 422 `batch_too_large`, without `Retry-After`.
- Customers with a minute limit get `RateLimit-Limit` and `RateLimit-Remaining` (lookups they can still do right now) on every answer from `/lookup` and `/batch`, errors included, so that their programmers can slow down in time.
- Requests that come in at the same moment don't get past a limit, and neither does a restart of the server.

What customers already used today, according to the database we have, counts too. Bills and `/usage` must stay correct. Standard library only, with tests.
