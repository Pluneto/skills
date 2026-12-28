from .amounts import piece_length
from .days import until
from .errors import Refused
from .fabrics import check, listing, price
from .orders import add_piece, cost, create, get, pieces, total


def left(db, code):
    on_rolls = db.execute("SELECT coalesce(sum(cm), 0) FROM rolls WHERE fabric = ?", (code,)).fetchone()[0]
    reserved = db.execute("SELECT coalesce(sum(cm), 0) FROM pieces JOIN orders ON orders.id = order_id "
                          "WHERE fabric = ? AND state = 'reserved'", (code,)).fetchone()[0]
    return max(on_rolls - reserved, 0)


def fabrics(db):
    return [{"code": row["code"], "name": row["name"], "price": price(db, row["code"]) / 100, "longest": left(db, row["code"]) / 100}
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
    lines = wanted(db, body)
    for code, cm in lines:
        if cm > left(db, code):
            raise Refused("not_enough", f"not enough {code}")
    number, name = create(db, body["email"], "reserved")
    for code, cm in lines:
        roll = db.execute("SELECT id FROM rolls WHERE fabric = ? ORDER BY cm < ?, cm, id LIMIT 1", (code, cm)).fetchone()["id"]
        add_piece(db, number, code, roll, cm)
    db.commit()
    return show_order(db, name)


def show_order(db, number):
    row = get(db, number)
    lines = [{"fabric": piece["fabric"], "metres": piece["cm"] / 100, "price": round(cost(db, piece["fabric"], piece["cm"]), 2)}
             for piece in pieces(db, row)]
    return {"number": number, "email": row["email"], "state": row["state"], "until": until(row["day"]), "total": total(db, row), "lines": lines}
