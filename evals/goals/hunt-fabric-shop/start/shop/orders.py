from .amounts import piece_length, show
from .days import today, until
from .errors import Refused
from .fabrics import check, price
from .rolls import cut, find


def next_number(db):
    year = today()[:4]
    count = db.execute("SELECT count(*) FROM orders WHERE number LIKE ?", (year + "-%",)).fetchone()[0]
    return f"{year}-{count + 1:04}"


def create(db, email, state):
    number, day = next_number(db), today()
    order = db.execute("INSERT INTO orders (number, email, day, state, closed) VALUES (?, ?, ?, ?, ?)",
                       (number, email, day, state, day if state == "sold" else None)).lastrowid
    return order, number


def add_piece(db, order, fabric, roll, cm, paid=None):
    db.execute("INSERT INTO pieces (order_id, fabric, roll, cm, paid) VALUES (?, ?, ?, ?, ?)", (order, fabric, roll, cm, paid))


def cost(db, fabric, cm):
    return price(db, fabric) / 100 * (cm / 100)


def sell(db, code, metres):
    check(db, code)
    cm = piece_length(metres)
    roll = find(db, code, cm)["id"]
    paid = int(cost(db, code, cm) * 100)
    cut(db, roll, cm)
    order, _ = create(db, None, "sold")
    add_piece(db, order, code, roll, cm, paid)
    db.commit()
    return f"sold {show(cm)} m {code} from roll {roll}, {show(paid)}"


def get(db, number):
    row = db.execute("SELECT * FROM orders WHERE number = ?", (number,)).fetchone()
    if row is None:
        raise Refused("no_order", f"no order {number}")
    return row


def get_reserved(db, number):
    order = get(db, number)
    if order["state"] != "reserved":
        raise Refused("not_reserved", f"{number} is {order['state']}")
    return order


def pieces(db, order):
    return db.execute("SELECT * FROM pieces WHERE order_id = ? ORDER BY id", (order["id"],)).fetchall()


def total(db, order):
    return round(sum(cost(db, piece["fabric"], piece["cm"]) for piece in pieces(db, order)), 2)


def pickup(db, number):
    order = get_reserved(db, number)
    amount = total(db, order)
    for piece in pieces(db, order):
        cut(db, piece["roll"], piece["cm"])
        db.execute("UPDATE pieces SET paid = ? WHERE id = ?", (int(cost(db, piece["fabric"], piece["cm"]) * 100), piece["id"]))
    db.execute("UPDATE orders SET state = 'sold', closed = ? WHERE number = ?", (today(), number))
    db.commit()
    return f"picked up {number}, {amount:.2f}"


def cancel(db, number):
    get_reserved(db, number)
    db.execute("DELETE FROM pieces WHERE order_id IN (SELECT id FROM orders WHERE number = ?)", (number,))
    db.execute("DELETE FROM orders WHERE number = ?", (number,))
    db.commit()


def tidy(db):
    old = [row["id"] for row in db.execute("SELECT id, day FROM orders WHERE state = 'reserved'") if until(row["day"]) < today()]
    db.executemany("UPDATE orders SET state = 'expired' WHERE id = ?", [(number,) for number in old])
    db.commit()
    return len(old)


def open_orders(db):
    rows = db.execute("SELECT * FROM orders WHERE state = 'reserved' ORDER BY day, id").fetchall()
    return [f"{row['number']}  {row['email']}  until {until(row['day'])}  {total(db, row):.2f}" for row in rows]


def day(db, name):
    count, cm, paid = db.execute("SELECT count(*), coalesce(sum(cm), 0), coalesce(sum(paid), 0) FROM pieces "
                                 "JOIN orders ON orders.id = order_id WHERE state = 'sold' AND closed = ?", (name,)).fetchone()
    return f"{name}  pieces {count}  metres {show(cm)}  paid {show(paid)}"
