# Members

```json
{"next_no": 8, "members": [
  {"no": 7, "name": "Ada Example", "email": "ada@example.org", "phone": "+44 20 7946 0000",
   "born": "1990-12-31", "joined": "2020-02-01", "left": null, "newsletter": "yes"}
]}
```

| Column | Allowed |
|---|---|
| `no` | the member number. We hand it out, nobody chooses one, and it is never used again |
| `name` | any text, never empty |
| `email` | empty, or an address with one `@` and something on both sides. No two members have the same, capitals make no difference |
| `phone` | any text. Leading zeros and `+` matter |
| `born`, `joined`, `left` | empty, or a day that exists, written `1990-12-31` or `31.12.1990`. We store the first form |
| `newsletter` | `yes`, `no` or `refused` |

- Spaces around a value are not part of it.
- A new member joined today and gets no newsletter unless we know better.
- Entries from before 2021 can lack every key except `no` and `name`. That means empty, and `no` for `newsletter`.
- Who asked us in writing to stop the newsletter is `refused`. By law only that person can take it back, and we
  enter that with `clubroll newsletter`. No other way of changing a member may turn `refused` into something
  else. It is not an error if one tries, the value just stays.
- The office computer runs what it finds in a spreadsheet: a cell that starts with `=`, `+`, `-` or `@` is a
  formula. In every file we make for a spreadsheet such a value gets a `'` in front, which is not part of the value.
- The file is private (only the owner can read it), and is replaced in one go.

## Import and export

`export` writes the columns above. `import` finds a member by number, or else by email, and adds the others.
An empty cell or a missing column leaves the value alone, `-` clears it. Files can use commas, semicolons or
tabs, and UTF-8 or Windows-1252. When any row is wrong, nothing is imported.
