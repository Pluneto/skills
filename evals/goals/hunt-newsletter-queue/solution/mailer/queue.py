from datetime import date
from zoneinfo import ZoneInfo

from .clock import day_bounds, now, stamp, typed
from .database import setting
from .readers import Readers, plain


class Unknown(Exception):
    pass


def newsletter(db, subject, body, at=None):
    planned = stamp(typed(at, ZoneInfo(setting(db, "zone")))) if at else None
    number = db.execute("INSERT INTO newsletters (subject, body, created, planned) VALUES (?, ?, ?, ?)",
                        (subject, body, stamp(now()), planned)).lastrowid
    found = Readers(db).active()
    db.executemany("INSERT INTO messages (newsletter, subscriber) VALUES (?, ?)", [(number, row["id"]) for row in found])
    db.commit()
    return number, len(found)


def get(db, number):
    row = db.execute("SELECT * FROM newsletters WHERE id = ?", (number,)).fetchone()
    if row is None:
        raise Unknown(f"no newsletter {number}")
    return row


def next_due(db):
    moment = stamp(now())
    return db.execute("""
        SELECT messages.*, newsletters.subject, newsletters.body, subscribers.email, subscribers.name
        FROM messages JOIN newsletters ON newsletters.id = messages.newsletter
        JOIN subscribers ON subscribers.id = messages.subscriber
        WHERE state = 'waiting' AND (planned IS NULL OR planned <= ?) AND (due IS NULL OR due <= ?)
        ORDER BY messages.newsletter, messages.id LIMIT 1""", (moment, moment)).fetchone()


def counts(db, number):
    found = dict(db.execute("SELECT state, count(*) FROM messages WHERE newsletter = ? GROUP BY state", (number,)))
    return {state: found.get(state, 0) for state in ("sent", "waiting", "failed", "skipped")}


def status(db, number):
    row = get(db, number)
    found = counts(db, number)
    is_planned = row["planned"] and row["planned"] > stamp(now())
    word = "planned" if is_planned else "running" if found["waiting"] else "finished"
    parts = [f"{state} {count}" for state, count in found.items()]
    return "  ".join([str(number), row["subject"], *parts, word])


def failures(db, number):
    get(db, number)
    rows = db.execute("SELECT email, reason FROM messages JOIN subscribers ON subscribers.id = subscriber "
                      "WHERE newsletter = ? AND state = 'failed' ORDER BY messages.id", (number,))
    return [f"{row['email']}  {row['reason']}" for row in rows]


def other_mail(db, message):
    rows = db.execute("SELECT email FROM messages JOIN subscribers ON subscribers.id = subscriber "
                      "WHERE newsletter = ? AND messages.id != ? AND (state = 'sent' OR in_hand = 1 OR reason = 'interrupted')",
                      (message["newsletter"], message["id"]))
    return any(plain(row["email"]) == plain(message["email"]) for row in rows)


def finish(db):
    waiting = "EXISTS (SELECT 1 FROM messages WHERE newsletter = newsletters.id AND state = 'waiting')"
    db.execute(f"UPDATE newsletters SET finished = NULL WHERE finished IS NOT NULL AND {waiting}")
    db.execute(f"UPDATE newsletters SET finished = ? WHERE finished IS NULL AND NOT {waiting}", (stamp(now()),))
    db.commit()


def retry(db, number):
    db.execute("BEGIN IMMEDIATE")
    get(db, number)
    readers, queued = Readers(db), set()
    failed = db.execute("SELECT messages.*, email FROM messages JOIN subscribers ON subscribers.id = subscriber "
                        "WHERE newsletter = ? AND state = 'failed' ORDER BY messages.id", (number,)).fetchall()
    for message in failed:
        if message["reason"] == "interrupted":
            continue
        reader = plain(message["email"])
        if reader not in queued and readers.is_active(reader) and not other_mail(db, message):
            queued.add(reader)
            db.execute("UPDATE messages SET state = 'waiting', tries = 0, due = NULL, reason = NULL WHERE id = ?", (message["id"],))
    if queued:
        db.execute("UPDATE newsletters SET finished = NULL WHERE id = ?", (number,))
    db.commit()
    return len(queued), len(failed)


def handed_over(db, day):
    bounds = day_bounds(day, ZoneInfo(setting(db, "zone")))
    return db.execute("SELECT count(*) FROM handovers WHERE at >= ? AND at < ?", bounds).fetchone()[0]


def usage(db, day):
    return f"{day}  {handed_over(db, date.fromisoformat(day))} of {setting(db, 'limit')}"
