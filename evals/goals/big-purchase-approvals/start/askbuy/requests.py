from . import people
from .errors import AskError
from .values import show_amount, today

SELECT = "SELECT r.*, p.name AS asker FROM requests r JOIN people p ON p.id = r.person_id"


def get(con, number):
    request = con.execute(f"{SELECT} WHERE r.id = ?", (number,)).fetchone()
    if request is None:
        raise AskError(f"there is no request {number}")
    return request


def ask(con, title, cents, team=None):
    person = people.acting(con)
    if team is not None:
        known = con.execute("SELECT team FROM people WHERE team = ? ORDER BY id", (team,)).fetchone()
        if known is None:
            raise AskError(f"there is no team {team}")
        team = known["team"]
    number = con.execute("INSERT INTO requests (person_id, team, title, cents, asked) VALUES (?, ?, ?, ?, ?)",
                         (person["id"], team or person["team"], title, cents, today())).lastrowid
    people.note(con, person["name"], f"ask {number} {show_amount(cents)}", number)
    return number


def check_open(request):
    if request["status"] != "open":
        raise AskError(f"request {request['id']} is {request['status']}")


def may_decide(person, request):
    if person["id"] == request["person_id"]:
        return False
    if person["role"] == "head":
        return person["team"].casefold() == request["team"].casefold()
    return person["role"] in ("treasurer", "board")


def decide(con, number, kind, reason=""):
    person = people.acting(con)
    request = get(con, number)
    check_open(request)
    if not may_decide(person, request):
        raise AskError(f"you can't decide on request {number}")
    con.execute("INSERT INTO decisions (request_id, person_id, kind, day, reason) VALUES (?, ?, ?, ?, ?)",
                (number, person["id"], kind, today(), reason))
    con.execute("UPDATE requests SET status = ? WHERE id = ?", ("approved" if kind == "approve" else "rejected", number))
    people.note(con, person["name"], f"{kind} {number}" + (f" {reason}" if reason else ""), number)


def bought(con, number, cents):
    person = people.acting(con)
    request = get(con, number)
    if request["status"] != "approved":
        raise AskError(f"request {number} is {request['status']}")
    con.execute("UPDATE requests SET status = 'bought', price = ? WHERE id = ?", (cents, number))
    people.note(con, person["name"], f"bought {number} {show_amount(cents)}", number)


def decisions(con, number, kind):
    return con.execute("SELECT d.*, p.name FROM decisions d JOIN people p ON p.id = d.person_id"
                       " WHERE d.request_id = ? AND d.kind = ? ORDER BY d.id", (number, kind)).fetchall()
