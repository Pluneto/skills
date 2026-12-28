from . import people
from .errors import AskError
from .values import show_amount


def set_budget(con, team, year, cents):
    person = people.acting(con)
    if person["role"] != "treasurer":
        raise AskError("only a treasurer sets budgets")
    team = people.team_name(con, team)
    con.execute("INSERT INTO budgets (team, year, cents) VALUES (?, ?, ?)"
                " ON CONFLICT (team, year) DO UPDATE SET cents = excluded.cents", (team, year, cents))
    people.note(con, person["name"], f"budget {team} {year} {show_amount(cents)}")


def used(con, team, year, without=None):
    return con.execute("SELECT coalesce(sum(coalesce(price, cents)), 0) FROM requests WHERE team = ? AND asked LIKE ?"
                       " AND status IN ('approved', 'bought') AND id IS NOT ?", (team, year + "-%", without)).fetchone()[0]


def check(con, request):
    year = request["asked"][:4]
    budget = con.execute("SELECT cents FROM budgets WHERE team = ? AND year = ?", (request["team"], year)).fetchone()
    if budget is None:
        return
    over = used(con, request["team"], year, request["id"]) + request["cents"] - budget["cents"]
    if over > 0:
        raise AskError(f"over budget by {show_amount(over)}")


def listing(con, year):
    for budget in con.execute("SELECT * FROM budgets WHERE year = ? ORDER BY team", (year,)).fetchall():
        spent = used(con, budget["team"], year)
        yield "  ".join([budget["team"], *(show_amount(cents) for cents in (budget["cents"], spent, budget["cents"] - spent))])
