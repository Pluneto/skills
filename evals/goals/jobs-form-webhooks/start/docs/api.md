# API

JSON in, JSON out. Errors look like `{"error": "code"}`: 404 `not_found` for an unknown path or id, 400 `bad_request`
for a body that doesn't fit.

| Call | Answer |
|---|---|
| `POST /forms` `{"name", "fields": [{"name", "private"}]}` | 201 `{"id", "name", "fields"}`. `private` can be left out |
| `POST /forms/{id}/submissions` `{"values": {"field": "text"}}` | 201 `{"id", "form_id"}`. Every key has to be a field of the form |
| `GET /submissions/{id}` | 200 `{"id", "form_id", "values"}` |
| `DELETE /submissions/{id}` | 204, erases it, see `privacy.md` |
| `POST /forms/{id}/hooks` `{"url", "secret"}` | 201 `{"id", "form_id", "url", "active"}` |
| `GET /hooks/{id}` | 200, the hook |
| `PATCH /hooks/{id}` any of `{"url", "secret", "active"}` | 200, the hook |
