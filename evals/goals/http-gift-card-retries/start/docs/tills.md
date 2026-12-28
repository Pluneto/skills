# Tills

| Firmware | Shops | Retry key |
|---|---|---|
| 4 and newer | most | the header `Idempotency-Key` |
| 3 | the two oldest shops | can't set headers; sends the field `request_id` in the JSON body |
| 2 | the market stall | sends `request_id` as well, but always as an empty string. That means: no key |

The server doesn't do anything with either of them yet.

A key is 1 to 64 visible ASCII characters, no spaces. The tills use things like `T7/2026-03-01#118` and don't promise
any other shape. Anything else in the header or in `request_id` is a programming error in the till and should answer
400 `bad_key`, so that we hear about it. If a till sends both, the header counts.

After a timeout a till sends its request again after 2 seconds, then after 10, then once an hour until it gets any
answer. Some tills write the fields of the body in another order the second time.
