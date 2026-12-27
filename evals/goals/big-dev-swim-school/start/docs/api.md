# API

JSON in, JSON out. Every call needs `Authorization: Bearer TOKEN`: the token of the office or that of a family. Without a
known token: 401 `unauthorized`. Errors look like `{"error": "code"}`. An unknown path or id answers 404 `not_found`, a
body that isn't a JSON object 400 `bad_json`, a field that doesn't fit 422 `invalid_FIELD`, such as `invalid_name`.

Dates look like `2026-03-02`, times of day like `16:30`, both on the clock in Amsterdam. Moments look like
`2026-03-02T15:30:00Z`, in UTC. Money is in whole cents.

"Office" means that only the office can do it; a family gets 403 `office_only`.

| Call | Answer |
|---|---|
| `POST /families` `{"name"}` office | 201 `{"id", "name", "token"}`. The token is shown only here |
| `POST /families/{id}/children` `{"name", "level"}` | 201, the child `{"id", "family", "name", "level"}`. `level` is 1 to 6 |
| `GET /families/{id}/children` | 200 `{"children": [...]}` |
| `PATCH /children/{id}` `{"level"}` office | 200, the child |
| `GET /families/{id}/account` | 200 `{"owes_cents", "lines": [{"at", "kind", "cents", "text"}]}`, oldest line first |
| `POST /families/{id}/payments` `{"cents"}` office | 201, the line |
| `GET /families/{id}/enrolments` | 200 `{"enrolments": [...]}`, oldest first |
| `POST /courses` `{"name", "level", "first_day", "time", "lessons", "places", "price_cents"}` office | 201, the course |
| `GET /courses`, `GET /courses?level=2` | 200 `{"courses": [...]}`, by first day, then id |
| `GET /courses/{id}` | 200, the course |
| `GET /courses/{id}/register` office | 200 `{"children": [{"child", "name", "family"}]}`, by name |
| `POST /enrolments` `{"child", "course"}` | 201, the enrolment. No place left: 409 `full` |
| `DELETE /enrolments/{id}` | 200, the enrolment, now `left` |
| `GET /log` office | 200 `{"log": [{"at", "who", "action", "subject"}]}`, oldest first |

A course is `{"id", "name", "level", "first_day", "time", "lessons", "places", "price_cents", "free"}`: one lesson a week
from `first_day` on. `lessons` is 1 to 40, `places` 1 to 100. `free` is the number of places somebody can take.

An enrolment is `{"id", "child", "course", "status"}`. `status` is `active` or `left`.
