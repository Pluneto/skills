# The job file

```json
{
  "hours": {"from": 8, "to": 16},
  "closed": ["2026-03-09"],
  "crew": [
    {"name": "Ada", "skills": ["wood", "paint"]},
    {"name": "Ben", "skills": ["engine"]}
  ],
  "jobs": [
    {"id": "sand-7", "boat": "Merle", "title": "Sand the hull", "skill": "wood", "hours": 6},
    {"id": "coat-7", "boat": "Merle", "title": "First coat", "skill": "paint", "hours": 10,
     "after": ["sand-7"], "due": "2026-03-04", "rank": 2}
  ]
}
```

- `hours` can be missing, then it is 8 to 16. `closed`, `after`, `due` and `rank` can be missing too.
- `places` at the top says how many boats fit where: `{"slip": 1}`.
- Somebody can have `"away": ["2026-03-04", "2026-03-10/2026-03-13", "2026-03-05 08-12"]`.
- A job can have `people` (how many), `who` (a name or a list), `place`, `dry` (hours), `fixed` (`"2026-03-05 10"`), `done` (`true`) and `left` (hours still to do).
- A key that yard doesn't know is not an error. The office keeps prices and phone numbers in there.
- yard never writes to the file.

## The older form

Files from before 2025 have the crew as `{"Ada": "wood, paint", "Ben": "engine"}`, in the order of the list, hours as text such as `"6h"`, and `needs` instead of `after`. They still work. Files mix both forms, because people copy jobs from old ones.
