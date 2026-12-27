from .clock import now, stamp

BOUNCES = 3


class Unknown(Exception):
    pass


def plain(email):
    return email.strip().lower()


class Readers:
    def __init__(self, db):
        self.rows, self.left, self.bounced = {}, {}, {}
        for row in db.execute("SELECT * FROM subscribers ORDER BY joined, id"):
            self.rows[plain(row["email"])] = row
        for row in db.execute("SELECT * FROM unsubscribed"):
            reader = plain(row["email"])
            self.left[reader] = max(row["at"], self.left.get(reader, ""))
        for row in db.execute("SELECT * FROM bounces"):
            self.bounced.setdefault(plain(row["email"]), []).append(row["at"])

    def joined(self, email):
        row = self.rows.get(plain(email))
        return row["joined"] if row else ""

    def has_left(self, email):
        left = self.left.get(plain(email))
        return left is not None and left >= self.joined(email)

    def is_blocked(self, email):
        return sum(at >= self.joined(email) for at in self.bounced.get(plain(email), [])) >= BOUNCES

    def is_active(self, email):
        return plain(email) in self.rows and not self.has_left(email) and not self.is_blocked(email)

    def why_not(self, email):
        if self.is_active(email):
            return None
        return "unsubscribed" if plain(email) not in self.rows or self.has_left(email) else "blocked"

    def active(self):
        return sorted((row for reader, row in self.rows.items() if self.is_active(reader)), key=lambda row: row["id"])


def remove(db, table, email):
    for row in db.execute(f"SELECT rowid AS number, email FROM {table}").fetchall():
        if plain(row["email"]) == plain(email):
            db.execute(f"DELETE FROM {table} WHERE rowid = ?", (row["number"],))


def subscribe(db, email, name=None):
    if "@" not in email:
        raise ValueError(f"'{email}' is not an address")
    db.execute("BEGIN IMMEDIATE")
    remove(db, "unsubscribed", email)
    remove(db, "bounces", email)
    if plain(email) not in Readers(db).rows:
        db.execute("INSERT INTO subscribers (email, name, joined) VALUES (?, ?, ?)", (email, name, stamp(now())))
    db.commit()


def unsubscribe(db, email):
    db.execute("INSERT INTO unsubscribed (email, at) VALUES (?, ?)", (email, stamp(now())))
    db.commit()


def bounce(db, email):
    db.execute("INSERT INTO bounces (email, at) VALUES (?, ?)", (email, stamp(now())))
    db.commit()
