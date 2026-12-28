import secrets

from . import ledger, log
from .errors import not_found


def add_family(db, who, name):
    token = secrets.token_urlsafe(16)
    family_id = db.execute("INSERT INTO families (name, token) VALUES (?, ?)", (name, token)).lastrowid
    log.write(db, who, "add_family", f"family {family_id}")
    return {"id": family_id, "name": name, "token": token}


def family(db, family_id):
    row = db.execute("SELECT id, name FROM families WHERE id = ?", (family_id,)).fetchone()
    if row is None:
        raise not_found()
    return dict(row)


def family_of_token(db, token):
    row = db.execute("SELECT id FROM families WHERE token = ?", (token,)).fetchone()
    return row and row["id"]


def add_child(db, who, family_id, name, level):
    family(db, family_id)
    child_id = db.execute("INSERT INTO children (family_id, name, level) VALUES (?, ?, ?)",
                          (family_id, name, level)).lastrowid
    log.write(db, who, "add_child", f"child {child_id}")
    return child(db, child_id)


def child(db, child_id):
    row = db.execute("SELECT id, family_id AS family, name, level FROM children WHERE id = ?", (child_id,)).fetchone()
    if row is None:
        raise not_found()
    return dict(row)


def children(db, family_id):
    family(db, family_id)
    rows = db.execute("SELECT id, family_id AS family, name, level FROM children WHERE family_id = ? ORDER BY id",
                      (family_id,))
    return [dict(row) for row in rows]


def set_level(db, who, child_id, level):
    child(db, child_id)
    db.execute("UPDATE children SET level = ? WHERE id = ?", (level, child_id))
    log.write(db, who, "set_level", f"child {child_id}")
    return child(db, child_id)


def pay(db, who, family_id, cents):
    family(db, family_id)
    ledger.add(db, family_id, "payment", -cents, "Payment")
    log.write(db, who, "payment", f"family {family_id}")
    return ledger.lines(db, family_id)[-1]


def account(db, family_id):
    family(db, family_id)
    return {"owes_cents": ledger.owes(db, family_id), "lines": ledger.lines(db, family_id)}
