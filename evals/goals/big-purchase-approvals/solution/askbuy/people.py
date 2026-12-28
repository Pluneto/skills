import os

from .errors import AskError
from .values import today

ROLES = ("member", "head", "treasurer", "board")


def find(con, name):
    person = con.execute("SELECT * FROM people WHERE name = ?", (name,)).fetchone()
    if person is None:
        raise AskError(f"nobody is called {name}")
    if person["gone"]:
        raise AskError(f"{person['name']} has left")
    return person


def acting(con):
    name = os.environ.get("ASKBUY_USER")
    if not name:
        raise AskError("who are you? Set ASKBUY_USER")
    return find(con, name)


def check_may_change(con):
    if con.execute("SELECT count(*) FROM people").fetchone()[0]:
        person = acting(con)
        if person["role"] not in ("treasurer", "board"):
            raise AskError("only the board and treasurers change people")
        return person["name"]
    return os.environ.get("ASKBUY_USER") or "nobody"


def add(con, name, role, team):
    by = check_may_change(con)
    if con.execute("SELECT 1 FROM people WHERE name = ?", (name,)).fetchone():
        raise AskError(f"{name} is there already")
    con.execute("INSERT INTO people (name, role, team) VALUES (?, ?, ?)", (name, role, team))
    note(con, by, f"person add {name}")


def set_role(con, name, role):
    by = check_may_change(con)
    person = find(con, name)
    con.execute("UPDATE people SET role = ? WHERE id = ?", (role, person["id"]))
    note(con, by, f"person role {person['name']} {role}")


def leave(con, name):
    by = check_may_change(con)
    person = find(con, name)
    con.execute("UPDATE people SET gone = 1 WHERE id = ?", (person["id"],))
    note(con, by, f"person leave {person['name']}")


def listing(con):
    for person in con.execute("SELECT * FROM people WHERE NOT gone ORDER BY name"):
        yield f"{person['name']}  {person['role']}  {person['team']}"


def team_name(con, team):
    known = con.execute("SELECT team FROM people WHERE team = ? ORDER BY id", (team,)).fetchone()
    if known is None:
        raise AskError(f"there is no team {team}")
    return known["team"]


def note(con, name, what, request=None):
    con.execute("INSERT INTO log (day, person, what, request_id) VALUES (?, ?, ?, ?)", (today(), name, what, request))
