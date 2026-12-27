from .amounts import centimetres, show
from .errors import Refused
from .fabrics import check


def receive(db, code, metres):
    check(db, code)
    number = db.execute("INSERT INTO rolls (fabric, cm) VALUES (?, ?)", (code, centimetres(metres))).lastrowid
    db.commit()
    return number


def get(db, number):
    row = db.execute("SELECT * FROM rolls WHERE id = ?", (number,)).fetchone()
    if row is None:
        raise Refused("no_roll", f"no roll {number}")
    return row


def reserved(db, roll):
    return db.execute("SELECT coalesce(sum(cm), 0) FROM pieces JOIN orders ON orders.id = order_id "
                      "WHERE roll = ? AND state = 'reserved'", (roll,)).fetchone()[0]


def find(db, code, cm):
    row = db.execute("SELECT * FROM rolls WHERE fabric = ? AND cm >= ? ORDER BY cm, id LIMIT 1", (code, cm)).fetchone()
    if row is None:
        raise Refused("not_enough", f"no roll of {code} has {show(cm)} m")
    return row


def cut(db, roll, cm):
    db.execute("UPDATE rolls SET cm = cm - ? WHERE id = ?", (cm, roll))


def stocktake(db, number, metres):
    get(db, number)
    db.execute("UPDATE rolls SET cm = ? WHERE id = ?", (centimetres(metres), number))
    db.commit()


def remove(db, number):
    get(db, number)
    db.execute("DELETE FROM rolls WHERE id = ?", (number,))
    db.commit()


def stock(db):
    return [f"{row['id']}  {row['fabric']}  {show(row['cm'])} m  free {show(row['cm'] - reserved(db, row['id']))} m"
            for row in db.execute("SELECT * FROM rolls WHERE cm > 0 ORDER BY fabric, id").fetchall()]
