# swimschool

The server behind the website of a swimming school: families, their children, courses, places and money. The website and
the screens in the office only talk to this server. Python 3, standard library only.

    python3 -m swimschool --db swimschool.db --office-token SECRET --port 8080

`--port 0` picks a free port. The first line printed is `listening on http://127.0.0.1:PORT`. One process runs at a time.

| File | What it does |
|---|---|
| `swimschool/server.py` | HTTP: routes, who is calling, input checks |
| `swimschool/people.py` | families and children |
| `swimschool/courses.py` | courses and their lessons |
| `swimschool/enrolments.py` | who is in which course |
| `swimschool/ledger.py` | what families owe and paid |
| `swimschool/log.py` | who changed what |
| `swimschool/database.py` | tables, older databases, transactions |
| `swimschool/clock.py` | the time, dates and times as text |
| `docs/api.md` | the calls |
| `docs/rules.md` | the rules of the school, for every call |
| `docs/database.md` | how we treat the database |

The time comes from `clock.now()`, Unix seconds. When the environment variable `SWIMSCHOOL_CLOCK` names a file, the time
is read from that file on every call; tests use this. The server has no background jobs: whatever happens because time
passes has to be right the next time somebody asks.

Tests: `python3 -m unittest`.
