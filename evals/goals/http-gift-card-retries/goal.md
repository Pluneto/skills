The tills in our shops often lose their connection. A till that gets no answer sends its request again, and then customers pay twice from their gift card. Make every POST safe to repeat.

- A till can send a retry key with any POST; `docs/tills.md` says how the different tills do that. The same key with the same request gets the first answer again, same status and body, plus the header `Idempotent-Replay: true`, and nothing happens twice.
- The same key with a different request (another path, or a body that means something else) answers 422 `key_reused`.
- Keys belong to a shop. Two shops can use the same key without noticing each other.
- A refusal for too little balance is an answer like any other and is repeated too, even if the card was topped up since. Answers with 400, 401, 404 or 422 are not kept, so the till can correct the request and resend it with the same key.
- A retry can come in while the first request is still busy, and after the server crashed halfway. In both cases the money moves exactly once.
- Keys are kept for 24 hours. After that the key is new again.
- For the helpdesk: `GET /requests/{key}`, with the key percent-encoded, answers 200 with `status` and `body` of the kept answer, else 404 `not_found`. A shop only sees its own.

Tills that send no key keep working as they do now. Standard library only, with tests.
