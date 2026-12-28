Our form service tells customers' servers about new submissions while the visitor waits. If such a server is slow the visitor sees a spinner, and if it is down the message is lost. Please send from the background and retry.

- `POST /forms/{id}/submissions` answers right away, whatever the receivers do. Once we answered 201, every hook gets its message, also when our server is killed and started again.
- A delivery succeeded when the receiver answers 2xx within 5 seconds. Otherwise we try again 1 minute, 5 minutes, 30 minutes and 2 hours after the attempt before it. When the fifth attempt fails too, the delivery is `failed`.
- A receiver that answers 429 or 503 with `Retry-After` in seconds isn't tried again sooner than it asks.
- A receiver that answers 410 is gone: its hook becomes inactive and everything still waiting for it is `cancelled`.
- However many messages wait for a slow receiver, other hooks get theirs on time.
- Every attempt of one delivery has the same `X-Delivery-Id` header, so that receivers can spot repeats.
- `GET /hooks/{id}/deliveries` answers `{"deliveries": [...]}`, oldest first, each with `id`, `submission_id`, `status` (`waiting`, `delivered`, `failed`, `cancelled`), `attempts` and `next_attempt_at` (Unix seconds, `null` when none is planned).
- `POST /deliveries/{id}/retry` sends a failed one again now, with the same schedule after it, and answers 202. Not failed: 409 `not_failed`.

What `docs/` says about hooks and privacy stays true. Standard library only, with tests.
