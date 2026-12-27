from .amounts import cents
from .database import changing
from .days import checked, today
from .errors import Refused


def check(db, code):
    if db.execute("SELECT 1 FROM fabrics WHERE code = ?", (code,)).fetchone() is None:
        raise Refused("no_fabric", f"no fabric {code}")


def add(db, code, name, amount):
    with changing(db):
        if db.execute("SELECT 1 FROM fabrics WHERE code = ?", (code,)).fetchone():
            raise Refused("bad_request", f"there is a fabric {code} already")
        db.execute("INSERT INTO fabrics (code, name) VALUES (?, ?)", (code, name))
        db.execute("INSERT INTO prices (fabric, day, cents) VALUES (?, ?, ?)", (code, today(), cents(amount)))


def set_price(db, code, amount, day=None):
    check(db, code)
    db.execute("INSERT INTO prices (fabric, day, cents) VALUES (?, ?, ?)", (code, checked(day or today()), cents(amount)))


def price(db, code, day):
    return db.execute("SELECT cents FROM prices WHERE fabric = ? ORDER BY day > ?, day DESC, id DESC LIMIT 1", (code, day)).fetchone()["cents"]


def listing(db):
    return db.execute("SELECT code, name FROM fabrics ORDER BY code").fetchall()
