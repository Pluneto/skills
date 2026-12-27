from . import clock


def add(db, family_id, kind, cents, text):
    if cents:
        db.execute("INSERT INTO ledger (family_id, at, kind, cents, text) VALUES (?, ?, ?, ?, ?)",
                   (family_id, clock.now(), kind, cents, text))


def lines(db, family_id):
    rows = db.execute("SELECT at, kind, cents, text FROM ledger WHERE family_id = ? ORDER BY id", (family_id,))
    return [{**row, "at": clock.moment_text(row["at"])} for row in rows]


def owes(db, family_id):
    return db.execute("SELECT COALESCE(SUM(cents), 0) FROM ledger WHERE family_id = ?", (family_id,)).fetchone()[0]
