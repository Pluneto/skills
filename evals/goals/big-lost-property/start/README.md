# lost property desk

The lost property desk of a swimming pool: visitors look on the public pages whether something was found, and the people at the desk keep the list.

    python3 -m desk --data data --port 8000
    python3 -m desk.report --data data 2026-03
    python3 -m unittest

`desk.app.make_app(folder)` returns the WSGI application. `DESK_TODAY=2026-03-20` in the environment replaces today's date.

| Path | Who | What |
|---|---|---|
| `GET /` | everybody | things we have, newest first; `?kind=bag` shows one kind |
| `GET /items/<id>` | everybody | one thing |
| `GET /items.json` | everybody | the same list for the town's app |
| `GET`, `POST /sign-in`, `POST /sign-out` | staff | `user` and `pin` |
| `GET /desk` | staff | everything, also what is gone |
| `GET`, `POST /desk/new` | staff | add a thing: `what`, `kind`, `found`, `where`, `private`, `valuable` |
| `GET /desk/items/<id>` | staff | one thing with its private note and history |
| `POST /desk/items/<id>/discard` | managers | give it to charity |

Read these before changing anything:

- [docs/house-rules.md](docs/house-rules.md): what the desk promises to visitors
- [docs/pages.md](docs/pages.md): how all pages and forms behave
- [docs/data.md](docs/data.md): the data folder, also what older versions left in it
