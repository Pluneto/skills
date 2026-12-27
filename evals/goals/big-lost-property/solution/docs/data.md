# The data folder

`desk.json` holds everything the pages change:

```json
{
  "next": 14,
  "items": [
    {"id": 13, "what": "Blue umbrella", "kind": "umbrella", "found": "2026-03-02", "where": "Pool 1",
     "private": "KM on the handle", "valuable": false, "state": "here",
     "history": [{"on": "2026-03-02", "did": "added", "by": "ines"}]}
  ]
}
```

- `state` is `here`, `returned` or `charity`.
- `claims` has one entry per claim: `code`, `item`, `made`, `state`, `name`, `contact`, `proof`, and as it goes on `accepted`, `reason`, `paper` and `ended`. `python3 -m desk.forget` deletes name, contact, proof and paper. A claim whose last day has passed is read as `lapsed`; the file follows with the next change.
- `history` has one entry per step with exactly the keys `on`, `did` and `by`. The auditor's program refuses anything else.
- Every change goes through `Store.changing()`. It locks the folder, because several people work at the desk at once and the report runs at night, and replaces the file in one step.
- Keys the site doesn't know are kept. Some things have a `"shelf"` that was typed in by hand.

## What older versions left

- Things from before 2025 have `"status": "in"` or `"status": "out"` instead of `state`: `in` is `here` and `out` is `returned`. They have no `valuable`, which means no, and may have no `history`.
- They are read as they are. The site rewrites them only when something happens to them.

`users.json` is made by hand: `{"ines": {"role": "desk", "pin": "<sha256 of user:pin>"}}`. The role is `desk` or `manager`.

Sessions are kept in memory. Restarting the site signs everybody out.
