We now have a few hundred seeds and people can't find anything, so the list needs filters, sorting and pages:

- Filters that work together with the search: `type` (tick several; `type` is then repeated in the address), `month` (1 to 12, what can be sown then; leave out seeds where we don't know), and `stock=1` (only what is still there).
- `sort`: `name` (the default), `new` (latest arrival first) or `packets` (most left first). Where we don't know the day or the number, the seed goes last. Equal ones are in name order.
- 20 seeds per page with `page`, the text "21 to 40 of 57" above the list, and links called "Previous page" and "Next page" where there is one. A number past the end shows the last page.
- Above the list, one link per active filter (search words included) that takes away just that one and keeps the rest.
- Turning the page, opening a seed and going back, and changing the form all keep whatever else was chosen. After changing a filter you start on page 1; the way back from a seed leads to the page you were on.
- "Download this list" gives everything that matches, all pages, in the same order.
- If nothing matches, say so, keep the form filled in, and link to `/` to start again.

These addresses go in the newsletter, so keep those names. Add tests and update the README.
