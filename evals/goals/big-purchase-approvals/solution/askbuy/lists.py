import csv

from . import people, requests, steps
from .values import show_amount


def show(con, number):
    request = requests.get(con, number)
    yield f"{number} {request['title']}  {show_amount(request['cents'])}  {request['status']}"
    yield f"asked by {request['asker']} for {request['team']} on {request['asked']}"
    if request["price"] is not None:
        yield f"bought for {show_amount(request['price'])}"
    for decision in con.execute("SELECT d.*, p.name, f.name AS principal FROM decisions d JOIN people p ON p.id = d.person_id"
                                " LEFT JOIN people f ON f.id = d.for_id WHERE d.request_id = ? AND d.kind = 'reject'", (number,)):
        yield f"rejected: {steps.who(decision)} {decision['day']} {decision['reason']}"
    given = steps.counting(con, request)
    if given and given[0]["step"] is None:
        yield from (f"approved: {steps.who(decision)} {decision['day']}" for decision in given)
        return
    for step, decision in steps.state(con, request):
        if decision is not None:
            yield f"{step}: {steps.who(decision)} {decision['day']}"
        elif request["status"] == "open":
            yield f"{step}: waiting"


def todo(con):
    person = people.acting(con)
    for request in con.execute(f"{requests.SELECT} WHERE r.status = 'open' ORDER BY r.asked, r.id").fetchall():
        right = steps.right(con, person, request)
        if right:
            line = [str(request["id"]), request["asked"], request["asker"], request["title"], show_amount(request["cents"])]
            yield "  ".join(line + ([f"for {right[1]['name']}"] if right[1] else []))


def listing(con, status=None, team=None):
    for request in con.execute(f"{requests.SELECT} WHERE (? IS NULL OR r.status = ?) AND (? IS NULL OR r.team = ?)"
                               " ORDER BY r.id", (status, status, team, team)):
        yield "  ".join([str(request["id"]), request["asked"], request["asker"], request["title"],
                         show_amount(request["cents"]), request["status"]])


def log(con, number=None):
    for row in con.execute("SELECT * FROM log WHERE ? IS NULL OR request_id = ? ORDER BY id", (number, number)):
        yield f"{row['day']}  {row['person']}  {row['what']}"


def export(con, year, file):
    with open(file, "w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle)
        out.writerow(["number", "asked", "person", "team", "title", "amount", "status", "approved_by", "price"])
        for request in con.execute(f"{requests.SELECT} WHERE r.asked LIKE ? ORDER BY r.id", (year + "-%",)).fetchall():
            names = [steps.who(decision) for decision in steps.counting(con, request)]
            price = "" if request["price"] is None else show_amount(request["price"])
            out.writerow([request["id"], request["asked"], request["asker"], request["team"], request["title"],
                          show_amount(request["cents"]), request["status"], ", ".join(names), price])
