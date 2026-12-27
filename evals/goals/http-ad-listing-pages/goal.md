People who scroll through our second-hand ads see some ads twice and never see others, because new ads and bumps shift the pages. Add a second way of paging to `GET /ads` and `GET /sellers/{name}/ads`:

- A request with `limit` (1 to 100) starts a walk and answers `{"items": [...], "next_cursor": "..."}`. The next page is the same request with `cursor` added. `limit` can change or be left out along the way; without it a page has 20 ads.
- Following `next_cursor` to the end gives every ad that was live the whole time exactly once, in the order of the moment the walk began, whatever is added, bumped, repriced or withdrawn meanwhile. Ads placed after the first page stay out.
- A page is only shorter than `limit` when nothing is left; `next_cursor` is `null` when there is no more.
- Phones repeat requests: a cursor can be used again.
- A cursor works for one hour after we gave it out, also after a restart. Later it answers 410 `cursor_expired`, however old it is.
- A cursor we never gave out, or one used with other filters, another sort or another list, answers 400 `bad_cursor`.
- While there is more, the answer also has the header `Link: <URL>; rel="next"`, with the path and query of the next page.

The current app uses `page` and `per_page` and must get exactly what it gets today. Mixing the two ways in one request answers 400 `bad_request`. Standard library only, with tests.
