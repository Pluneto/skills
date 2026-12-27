# API

JSON in, JSON out. Every call needs `Authorization: Bearer TOKEN`, else 401 `unauthorized`. Errors look like
`{"error": "code"}`. A body that isn't a JSON object answers 400 `bad_json`.

A notebook is `{"id", "name", "owner", "page_count", "role"}`. `role` is what the caller is in it: `owner`, `writer` or
`reader`.
A page is `{"id", "notebook_id", "author", "title", "text", "draft"}`.

| Call | Answer |
|---|---|
| `POST /notebooks` `{"name"}` | 201, the notebook |
| `GET /notebooks` | 200 `{"notebooks": [...]}` by name |
| `GET /notebooks/{id}` | 200, the notebook |
| `PATCH /notebooks/{id}` `{"name"}` | 200, the notebook |
| `DELETE /notebooks/{id}` | 204, the notebook and its pages are gone |
| `GET /notebooks/{id}/pages` | 200 `{"pages": [...]}` in the order they were added |
| `POST /notebooks/{id}/pages` `{"title", "text", "draft"}` | 201, the page. `draft` can be left out and is false then |
| `GET /pages/{id}` | 200, the page |
| `PATCH /pages/{id}` any of `{"title", "text", "draft", "notebook_id"}` | 200, the page. `notebook_id` moves it |
| `DELETE /pages/{id}` | 204 |
| `GET /search?q=heron` | 200 `{"pages": [...]}` with the words in title or text, upper and lower case alike |
| `GET /recent` | 200 `{"pages": [...]}`: the 20 pages changed last, newest first |
| `GET /notebooks/{id}/export` | 200, `text/markdown`: the pages one after the other |
| `GET /notebooks/{id}/members` | 200 `{"members": [{"user", "role"}]}` by name, without the owner |
| `PUT /notebooks/{id}/members/{user}` `{"role"}` | 200 `{"user", "role"}`. `role` is `reader` or `writer`, else 422 `invalid_role`. 422 `unknown_user`, 409 `is_owner` |
| `DELETE /notebooks/{id}/members/{user}` | 204. Published pages of the member stay, drafts are deleted |

Readers read. Writers also add, change and delete pages. The owner also renames and deletes the notebook and manages
members; members can remove themselves. Anything else on something you can see answers 403 `forbidden`.

`name` and `title` are text and not empty, `text` is text, `draft` is true or false; else 422 `invalid_name`,
`invalid_title`, `invalid_text`, `invalid_draft`.
