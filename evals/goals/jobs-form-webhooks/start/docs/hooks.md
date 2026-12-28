# What receivers can count on

- A new submission is sent as a POST to every active hook of the form that exists at that moment.
- The body is JSON: `{"event": "submission.created", "form_id", "submission_id", "values"}`.
- `X-Signature` is `sha256=` and the hex HMAC-SHA256 of the exact bytes of the body, with the secret of the hook.
- A change to the URL or the secret of a hook holds for everything we send from then on.
- An inactive hook gets nothing.
- We never follow a redirect. It could take the data of visitors to a server nobody agreed to, so an answer that isn't
  2xx is a failure.
