# What receivers can count on

- A new submission is sent as a POST to every active hook of the form that exists at that moment.
- The body is JSON: `{"event": "submission.created", "form_id", "submission_id", "values"}`.
- `X-Signature` is `sha256=` and the hex HMAC-SHA256 of the exact bytes of the body, with the secret of the hook.
- A change to the URL or the secret of a hook holds for everything we send from then on.
- An inactive hook gets nothing.
- We never follow a redirect. It could take the data of visitors to a server nobody agreed to, so an answer that isn't
  2xx is a failure.
- An answer that isn't 2xx within 5 seconds is tried again after 1 minute, 5 minutes, 30 minutes and 2 hours. After five
  attempts the delivery has failed. With 429 or 503 and `Retry-After` in seconds nothing goes to that hook for at least
  that long.
- An answer 410 makes the hook inactive and cancels everything that waits for it.
- `X-Delivery-Id` is the same for every attempt of one delivery. The same message can arrive twice, so check it.
