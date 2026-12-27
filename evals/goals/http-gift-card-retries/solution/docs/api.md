# API

JSON in, JSON out. Every call needs `Authorization: Bearer SECRET`, else 401 `unauthorized`. Errors look like
`{"error": "code"}`. An unknown path or card answers 404 `not_found`. A body that is not a JSON object answers 400
`bad_json`. `amount_cents` is a whole number from 1 to 100000, else 422 `invalid_amount`.

A card can be used in every shop.

| Call | Answer |
|---|---|
| `POST /cards` `{"amount_cents"}` | 201 `{"code", "balance_cents"}` |
| `GET /cards/{code}` | 200 `{"code", "balance_cents"}` |
| `POST /cards/{code}/topup` `{"amount_cents"}` | 200 `{"entry", "code", "balance_cents"}` |
| `POST /cards/{code}/redeem` `{"amount_cents"}` | 200 `{"entry", "code", "balance_cents"}`, or 409 `insufficient_balance` |
| `POST /transfers` `{"from", "to", "amount_cents"}` | 200 `{"from": card, "to": card}`, or 409 `insufficient_balance` |
| `GET /cards/{code}/entries` | 200 `{"entries": [{"entry", "shop", "kind", "amount_cents", "at"}]}`, oldest first |
| `GET /report?day=2026-03-01` | 200 `{"day", "shop", "issued", "topped_up", "redeemed"}`: cents of the calling shop on that UTC day |

| `GET /requests/{key}` | 200 `{"status", "body"}`: the kept answer for a retry key of the calling shop. The key is percent-encoded |

Fields the server doesn't know are ignored.

## Retry keys

Any POST can carry a retry key; `tills.md` says how. The same key with the same request gets the first answer again,
with the header `Idempotent-Replay: true`. The same key with another path or body answers 422 `key_reused`. Keys
belong to a shop and are kept for 24 hours. Successful answers and 409 are kept; 400, 401, 404 and 422 are not.
