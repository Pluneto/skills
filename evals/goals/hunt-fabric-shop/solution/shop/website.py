from .amounts import piece_length, show
from .database import changing
from .days import days_left, today, until
from .errors import Refused
from .fabrics import check, listing, price
from .orders import add_piece, change, changes, cost, create, get, pieces, state, total
from .rolls import find, longest


def fabrics(db):
    return [{"code": row["code"], "name": row["name"], "price": price(db, row["code"], today()) / 100, "longest": longest(db, row["code"]) / 100}
            for row in listing(db)]


def wanted(db, body):
    if not isinstance(body, dict) or not isinstance(body.get("email"), str) or "@" not in body["email"]:
        raise Refused("bad_request", "an email address is missing")
    lines = body.get("lines")
    if not isinstance(lines, list) or not lines or not all(isinstance(line, dict) for line in lines):
        raise Refused("bad_request", "the lines are missing")
    found = []
    for line in lines:
        if not isinstance(line.get("fabric"), str):
            raise Refused("bad_request", "a fabric is missing")
        check(db, line["fabric"])
        found.append((line["fabric"], piece_length(line.get("metres"))))
    return found


def order(db, body):
    with changing(db):
        lines = wanted(db, body)
        number, name = create(db, body["email"], "reserved")
        for code, cm in lines:
            add_piece(db, number, code, find(db, code, cm), cm)
    return show_order(db, name)


def change_order(db, number, body):
    if not isinstance(body, dict) or type(body.get("line")) is not int:
        raise Refused("bad_request", "the line is missing")
    *_, before, after = change(db, number, body["line"], body.get("metres"))
    sign = "+" if after > before else ""
    return {"order": show_order(db, number), "difference": f"{sign}{show(after - before)}"}


def show_order(db, number):
    row = get(db, number)
    lines = [{"fabric": piece["fabric"], "metres": piece["cm"] / 100, "price": cost(db, row, piece) / 100} for piece in pieces(db, row)]
    return {"number": number, "email": row["email"], "state": state(row), "until": until(row["day"]), "total": total(db, row) / 100, "lines": lines,
            "days_left": days_left(row["day"]) if state(row) == "reserved" else None, "cancelled": row["cancelled"],
            "changes": [{"day": old["day"], "line": old["line"], "from": f"{show(old['old_cm'])} m", "to": f"{show(old['new_cm'])} m"} for old in changes(db, row)]}
