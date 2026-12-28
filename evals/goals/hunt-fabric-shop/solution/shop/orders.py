from .amounts import piece_length, piece_price, show
from .database import changing, next_number
from .days import first_day, today, until
from .errors import Refused
from .fabrics import check, price
from .rolls import cut, find, longest


def create(db, email, state):
    day = today()
    number = next_number(db, day[:4])
    order = db.execute("INSERT INTO orders (number, email, day, state, closed) VALUES (?, ?, ?, ?, ?)",
                       (number, email, day, state, day if state == "sold" else None)).lastrowid
    return order, number


def add_piece(db, order, fabric, roll, cm, paid=None):
    db.execute("INSERT INTO pieces (order_id, fabric, roll, cm, paid) VALUES (?, ?, ?, ?, ?)", (order, fabric, roll, cm, paid))


def sell(db, code, metres):
    with changing(db):
        check(db, code)
        cm = piece_length(metres)
        roll = find(db, code, cm)
        paid = piece_price(price(db, code, today()), cm)
        cut(db, roll, cm)
        order, _ = create(db, None, "sold")
        add_piece(db, order, code, roll, cm, paid)
    return f"sold {show(cm)} m {code} from roll {roll}, {show(paid)}"


def get(db, number):
    row = db.execute("SELECT * FROM orders WHERE number = ?", (number,)).fetchone()
    if row is None:
        raise Refused("no_order", f"no order {number}")
    return row


def state(order):
    return "expired" if order["state"] == "reserved" and order["day"] < first_day() else order["state"]


def get_reserved(db, number):
    order = get(db, number)
    if state(order) != "reserved":
        raise Refused("not_reserved", f"{number} is {state(order)}")
    return order


def pieces(db, order):
    return db.execute("SELECT * FROM pieces WHERE order_id = ? ORDER BY id", (order["id"],)).fetchall()


def cost(db, order, piece):
    return piece_price(price(db, piece["fabric"], order["day"]), piece["cm"]) if piece["paid"] is None else piece["paid"]


def total(db, order):
    return sum(cost(db, order, piece) for piece in pieces(db, order))


def pickup(db, number):
    with changing(db):
        order = get_reserved(db, number)
        amount = total(db, order)
        db.execute("UPDATE orders SET state = 'sold', closed = ? WHERE id = ?", (today(), order["id"]))
        found = pieces(db, order)
        rolls = {piece["id"]: piece["roll"] for piece in found if take(db, piece, piece["roll"])}
        for piece in found:
            if piece["id"] not in rolls:
                rolls[piece["id"]] = find(db, piece["fabric"], piece["cm"])
                take(db, piece, rolls[piece["id"]])
            db.execute("UPDATE pieces SET paid = ?, roll = ? WHERE id = ?", (cost(db, order, piece), rolls[piece["id"]], piece["id"]))
    return f"picked up {number}, {show(amount)}"


def take(db, piece, roll):
    return db.execute("UPDATE rolls SET cm = cm - :cm WHERE id = :roll AND fabric = :fabric AND cm >= :cm",
                      {"cm": piece["cm"], "roll": roll, "fabric": piece["fabric"]}).rowcount == 1


def change(db, number, line, metres):
    with changing(db):
        order = get_reserved(db, number)
        found = pieces(db, order)
        if not 1 <= line <= len(found):
            raise Refused("no_line", f"{number} has no line {line}")
        piece, cm, before = found[line - 1], piece_length(metres), total(db, order)
        try:
            roll = find(db, piece["fabric"], cm, without=piece["id"])
        except Refused as problem:
            problem.more["longest"] = longest(db, piece["fabric"], piece["id"]) / 100
            raise
        db.execute("UPDATE pieces SET roll = ?, cm = ? WHERE id = ?", (roll, cm, piece["id"]))
        db.execute("INSERT INTO changes (order_id, day, line, old_cm, new_cm) VALUES (?, ?, ?, ?, ?)", (order["id"], today(), line, piece["cm"], cm))
        return piece["cm"], cm, before, total(db, order)


def changes(db, order):
    return db.execute("SELECT * FROM changes WHERE order_id = ? ORDER BY id", (order["id"],)).fetchall()


def renumbered(db):
    rows = db.execute("SELECT * FROM orders WHERE old_number IS NOT NULL AND email IS NOT NULL ORDER BY number").fetchall()
    return [f"{row['old_number']} -> {row['number']}  {row['email']}" for row in rows] or ["none"]


def cancel(db, number):
    with changing(db):
        db.execute("UPDATE orders SET state = 'cancelled', cancelled = ? WHERE id = ?", (today(), get_reserved(db, number)["id"]))


def tidy(db):
    with changing(db):
        return db.execute("UPDATE orders SET state = 'expired' WHERE state = 'reserved' AND day < ?", (first_day(),)).rowcount


def open_orders(db):
    rows = db.execute("SELECT * FROM orders WHERE state = 'reserved' AND day >= ? ORDER BY day, id", (first_day(),)).fetchall()
    return [f"{row['number']}  {row['email']}  until {until(row['day'])}  {show(total(db, row))}{'  changed' if changes(db, row) else ''}" for row in rows]


def day(db, name):
    count, cm, paid = db.execute("SELECT count(*), coalesce(sum(cm), 0), coalesce(sum(paid), 0) FROM pieces "
                                 "JOIN orders ON orders.id = order_id WHERE state = 'sold' AND closed = ?", (name,)).fetchone()
    return f"{name}  pieces {count}  metres {show(cm)}  paid {show(paid)}"
