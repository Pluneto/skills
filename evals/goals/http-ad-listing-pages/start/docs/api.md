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
