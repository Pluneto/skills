# API

Answers are JSON. Errors look like `{"error": "code"}`. All calls but `/health` need the header `X-Key`, else 401
`unknown_key`. An unknown path answers 404 `not_found`.

| Call | Answer |
|---|---|
| `GET /lookup?postcode=1011AB` | 200 `{"postcode": "1011AB", "town": "Amsterdam"}`. No such postcode: 404 `unknown_postcode`. Not a postcode: 400 `bad_postcode` |
| `POST /batch` `{"postcodes": ["1011AB", ...]}` | 200 `{"towns": {"1011AB": "Amsterdam", "9999ZZ": null}}`. 1 to 100 postcodes, else 400 `bad_request`. One that isn't a postcode: 400 `bad_postcode` |
| `GET /usage?day=2026-03-01` | 200 `{"day", "customer", "lookups"}`. Without `day`: today |
| `GET /health` | 200 `{"ok": true}` |

A postcode is four digits, not starting with 0, and two letters. Spaces and lower case are fine.

## Limits

Only billed lookups count, for all keys of a customer together. Over the limit, `/lookup` and `/batch` answer 429
`rate_limited` (60 seconds) or `daily_limit` (billing day, or both), with `Retry-After` in seconds. A batch is done
completely or not at all; one that is bigger than a limit answers 422 `batch_too_large`.

Customers with a minute limit get `RateLimit-Limit` and `RateLimit-Remaining` on every answer of these two calls.
