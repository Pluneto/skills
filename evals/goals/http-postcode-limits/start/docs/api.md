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
