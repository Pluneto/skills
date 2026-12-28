from .amounts import SHORTEST, centimetres, show
from .database import changing
from .days import first_day
from .errors import Refused
from .fabrics import check


def receive(db, code, metres):
    with changing(db):
        check(db, code)
        return db.execute("INSERT INTO rolls (fabric, cm) VALUES (?, ?)", (code, centimetres(metres))).lastrowid


def get(db, number):
    row = db.execute("SELECT * FROM rolls WHERE id = ? AND NOT removed", (number,)).fetchone()
    if row is None:
        raise Refused("no_roll", f"no roll {number}")
    return row


def reserved(db, roll, without=None):
    return db.execute("SELECT coalesce(sum(cm), 0) FROM pieces JOIN orders ON orders.id = order_id "
                      "WHERE roll = ? AND state = 'reserved' AND day >= ? AND pieces.id IS NOT ?", (roll, first_day(), without)).fetchone()[0]


def free(db, code, without=None):
    rows = db.execute("SELECT * FROM rolls WHERE fabric = ? AND cm > 0 ORDER BY cm, id", (code,)).fetchall()
    return [(max(row["cm"] - reserved(db, row["id"], without), 0), row["id"]) for row in rows]


def longest(db, code, without=None):
    return max((cm for cm, _ in free(db, code, without) if cm >= SHORTEST), default=0)


def find(db, code, cm, without=None):
    fitting = [roll for left, roll in sorted(free(db, code, without)) if left >= cm]
    if not fitting:
        raise Refused("not_enough", f"no roll of {code} has {show(cm)} m free")
    return fitting[0]


def cut(db, roll, cm):
    db.execute("UPDATE rolls SET cm = cm - ? WHERE id = ?", (cm, roll))


def stocktake(db, number, metres):
    with changing(db):
        get(db, number)
        cm = centimetres(metres)
        if cm < reserved(db, number):
            raise Refused("reserved", f"{show(reserved(db, number))} m of roll {number} are reserved")
        db.execute("UPDATE rolls SET cm = ? WHERE id = ?", (cm, number))


def remove(db, number):
    with changing(db):
        get(db, number)
        if reserved(db, number):
            raise Refused("reserved", f"{show(reserved(db, number))} m of roll {number} are reserved")
        db.execute("UPDATE rolls SET cm = 0, removed = 1 WHERE id = ?", (number,))


def stock(db):
    return [f"{row['id']}  {row['fabric']}  {show(row['cm'])} m  free {show(max(row['cm'] - reserved(db, row['id']), 0))} m"
            for row in db.execute("SELECT * FROM rolls WHERE cm > 0 ORDER BY fabric, id").fetchall()]
