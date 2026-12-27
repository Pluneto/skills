import csv

from . import requests
from .values import show_amount


def show(con, number):
    request = requests.get(con, number)
    yield f"{number} {request['title']}  {show_amount(request['cents'])}  {request['status']}"
    yield f"asked by {request['asker']} for {request['team']} on {request['asked']}"
    if request["price"] is not None:
        yield f"bought for {show_amount(request['price'])}"
    for decision in requests.decisions(con, number, "reject"):
        yield f"rejected: {decision['name']} {decision['day']} {decision['reason']}"
    for decision in requests.decisions(con, number, "approve"):
        yield f"approved: {decision['name']} {decision['day']}"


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
            names = [decision["name"] for decision in requests.decisions(con, request["id"], "approve")]
            price = "" if request["price"] is None else show_amount(request["price"])
            out.writerow([request["id"], request["asked"], request["asker"], request["team"], request["title"],
                          show_amount(request["cents"]), request["status"], ", ".join(names), price])
