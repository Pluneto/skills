# API

JSON in, JSON out. Errors look like `{"error": "code"}`. An unknown path or ad answers 404 `not_found`, a body that
doesn't fit 400 `bad_request`. The gateway in front of this server checks who is calling.

An ad is `{"id", "seller", "title", "text", "category", "price_cents", "bumped_at"}`. `bumped_at` is in Unix seconds.

| Call | Answer |
|---|---|
| `POST /ads` `{"seller", "title", "text", "category", "price_cents"}` | 201, the ad |
| `GET /ads/{id}` | 200, the ad |
| `PATCH /ads/{id}` any of `{"title", "text", "category", "price_cents"}` | 200, the ad |
| `POST /ads/{id}/bump` | 200, the ad, which counts as new again |
| `DELETE /ads/{id}` | 204, the ad is withdrawn |
| `GET /ads?category=&q=&sort=&page=&per_page=` | 200 `{"items": [ads], "page", "total"}` |
| `GET /sellers/{name}/ads?sort=&page=&per_page=` | the same, for one seller |

`page` starts at 1. `per_page` is 1 to 100, and 20 when left out. `total` is the number of ads on all pages.

## Scrolling without shifts

`GET /ads` and `GET /sellers/{name}/ads` also take `limit` (1 to 100, 20 when left out) and `cursor` instead of `page`
and `per_page`; mixing them answers 400. The answer is `{"items": [ads], "next_cursor"}`. The first request has a
`limit` only. Repeat it with `cursor` set to `next_cursor` until that is `null`. The header `Link: <URL>; rel="next"`
has the same next request.

The list is fixed when the walk begins; ads that stop being live are left out. A cursor works for one hour and can be
used again. After that: 410 `cursor_expired`. A cursor of another list or one we never gave out: 400 `bad_cursor`.
