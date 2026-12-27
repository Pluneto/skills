from .amounts import cents
from .days import checked, today
from .errors import Refused


def check(db, code):
    if db.execute("SELECT 1 FROM fabrics WHERE code = ?", (code,)).fetchone() is None:
        raise Refused("no_fabric", f"no fabric {code}")


def add(db, code, name, amount):
    if db.execute("SELECT 1 FROM fabrics WHERE code = ?", (code,)).fetchone():
        raise Refused("bad_request", f"there is a fabric {code} already")
    db.execute("INSERT INTO fabrics (code, name) VALUES (?, ?)", (code, name))
    db.execute("INSERT INTO prices (fabric, day, cents) VALUES (?, ?, ?)", (code, today(), cents(amount)))
    db.commit()


def set_price(db, code, amount, day=None):
    check(db, code)
    db.execute("INSERT INTO prices (fabric, day, cents) VALUES (?, ?, ?)", (code, checked(day or today()), cents(amount)))
    db.commit()


def price(db, code):
    return db.execute("SELECT cents FROM prices WHERE fabric = ? ORDER BY id DESC LIMIT 1", (code,)).fetchone()["cents"]


def listing(db):
    return db.execute("SELECT code, name FROM fabrics ORDER BY code").fetchall()
