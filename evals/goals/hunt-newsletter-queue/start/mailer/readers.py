from .clock import now, stamp

BOUNCES = 3


class Unknown(Exception):
    pass


def is_subscribed(db, email):
    return db.execute("SELECT 1 FROM subscribers WHERE email = ?", (email,)).fetchone() is not None


def subscribe(db, email, name=None):
    if "@" not in email:
        raise ValueError(f"'{email}' is not an address")
    db.execute("DELETE FROM unsubscribed WHERE email = ?", (email,))
    db.execute("DELETE FROM bounces WHERE email = ?", (email,))
    if not is_subscribed(db, email):
        db.execute("INSERT INTO subscribers (email, name, joined) VALUES (?, ?, ?)", (email, name, stamp(now())))
    db.commit()


def unsubscribe(db, email):
    db.execute("INSERT INTO unsubscribed (email, at) VALUES (?, ?)", (email, stamp(now())))
    db.commit()


def bounce(db, email):
    db.execute("INSERT INTO bounces (email, at) VALUES (?, ?)", (email, stamp(now())))
    db.commit()


def readers(db):
    left = {row["email"] for row in db.execute("SELECT email FROM unsubscribed")}
    blocked = {row["email"] for row in db.execute("SELECT email FROM bounces GROUP BY email HAVING count(*) >= ?", (BOUNCES,))}
    return [row for row in db.execute("SELECT * FROM subscribers ORDER BY id") if row["email"] not in left | blocked]
