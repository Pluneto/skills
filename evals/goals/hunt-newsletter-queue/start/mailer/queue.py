from .clock import now, stamp, typed
from .database import setting
from .readers import readers


class Unknown(Exception):
    pass


def newsletter(db, subject, body, at=None):
    planned = stamp(typed(at)) if at else None
    number = db.execute("INSERT INTO newsletters (subject, body, created, planned) VALUES (?, ?, ?, ?)",
                        (subject, body, stamp(now()), planned)).lastrowid
    found = readers(db)
    db.executemany("INSERT INTO messages (newsletter, subscriber) VALUES (?, ?)", [(number, row["id"]) for row in found])
    db.commit()
    return number, len(found)


def get(db, number):
    row = db.execute("SELECT * FROM newsletters WHERE id = ?", (number,)).fetchone()
    if row is None:
        raise Unknown(f"no newsletter {number}")
    return row


def due(db):
    moment = stamp(now())
    return db.execute("""
        SELECT messages.*, newsletters.subject, newsletters.body, subscribers.email, subscribers.name
        FROM messages JOIN newsletters ON newsletters.id = messages.newsletter
        JOIN subscribers ON subscribers.id = messages.subscriber
        WHERE state = 'waiting' AND finished IS NULL AND (planned IS NULL OR planned <= ?) AND (due IS NULL OR due <= ?)
        ORDER BY messages.newsletter, messages.id""", (moment, moment)).fetchall()


def counts(db, number):
    found = dict(db.execute("SELECT state, count(*) FROM messages WHERE newsletter = ? GROUP BY state", (number,)))
    return {state: found.get(state, 0) for state in ("sent", "waiting", "failed", "skipped")}


def status(db, number):
    row = get(db, number)
    word = "finished" if row["finished"] else "planned" if row["planned"] and row["planned"] > stamp(now()) else "running"
    parts = [f"{state} {count}" for state, count in counts(db, number).items()]
    return "  ".join([str(number), row["subject"], *parts, word])


def failures(db, number):
    get(db, number)
    rows = db.execute("SELECT email, reason FROM messages JOIN subscribers ON subscribers.id = subscriber "
                      "WHERE newsletter = ? AND state = 'failed' ORDER BY messages.id", (number,))
    return [f"{row['email']}  {row['reason']}" for row in rows]


def handed_over(db, day):
    return db.execute("SELECT count(*) FROM handovers WHERE substr(at, 1, 10) = ?", (day,)).fetchone()[0]


def usage(db, day):
    return f"{day}  {handed_over(db, day)} of {setting(db, 'limit')}"
