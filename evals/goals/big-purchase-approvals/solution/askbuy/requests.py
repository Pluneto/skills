from . import budgets, people, steps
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
        team = people.team_name(con, team)
    number = con.execute("INSERT INTO requests (person_id, team, title, cents, asked) VALUES (?, ?, ?, ?, ?)",
                         (person["id"], team or person["team"], title, cents, today())).lastrowid
    people.note(con, person["name"], f"ask {number} {show_amount(cents)}", number)
    return number


def settle(con, number):
    request = get(con, number)
    step = steps.waiting(con, request)
    if step is None and request["status"] == "open":
        budgets.check(con, request)
        con.execute("UPDATE requests SET status = 'approved' WHERE id = ?", (number,))
    return f"{number} waits for {step}" if step and request["status"] == "open" else f"{number} approved"


def decide(con, number, kind, reason=""):
    person = people.acting(con)
    request = get(con, number)
    if request["status"] != "open":
        raise AskError(f"request {number} is {request['status']}")
    right = steps.right(con, person, request)
    if right is None:
        raise AskError(f"you can't decide on request {number} now")
    step, principal = right
    con.execute("INSERT INTO decisions (request_id, person_id, for_id, step, kind, day, reason) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (number, person["id"], principal and principal["id"], step, kind, today(), reason))
    who = f"{person['name']} for {principal['name']}" if principal else person["name"]
    people.note(con, who, f"{kind} {number}" + (f" {reason}" if reason else ""), number)
    if kind == "approve":
        return settle(con, number)
    con.execute("UPDATE requests SET status = 'rejected' WHERE id = ?", (number,))
    return None


def own(con, number):
    person = people.acting(con)
    request = get(con, number)
    if request["person_id"] != person["id"]:
        raise AskError(f"only {request['asker']} can do that")
    if request["status"] not in ("open", "approved"):
        raise AskError(f"request {number} is {request['status']}")
    return person, request


def change(con, number, cents):
    person, request = own(con, number)
    con.execute("UPDATE requests SET cents = ? WHERE id = ?", (cents, number))
    if cents > request["cents"]:
        con.execute("DELETE FROM decisions WHERE request_id = ?", (number,))
        con.execute("UPDATE requests SET status = 'open' WHERE id = ?", (number,))
    people.note(con, person["name"], f"change {number} {show_amount(cents)}", number)
    return settle(con, number)


def withdraw(con, number):
    person, _ = own(con, number)
    con.execute("UPDATE requests SET status = 'withdrawn' WHERE id = ?", (number,))
    people.note(con, person["name"], f"withdraw {number}", number)


def bought(con, number, cents):
    person = people.acting(con)
    request = get(con, number)
    if request["status"] != "approved":
        raise AskError(f"request {number} is {request['status']}")
    if cents * 10 > request["cents"] * 11:
        raise AskError(f"{show_amount(cents)} is more than 10% above {show_amount(request['cents'])}")
    con.execute("UPDATE requests SET status = 'bought', price = ? WHERE id = ?", (cents, number))
    people.note(con, person["name"], f"bought {number} {show_amount(cents)}", number)
