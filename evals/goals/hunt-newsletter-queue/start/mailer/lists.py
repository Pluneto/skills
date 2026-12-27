import csv
from datetime import datetime

from .clock import now, stamp
from .queue import counts
from .readers import BOUNCES, Unknown, is_subscribed


def import_file(db, path):
    imported = left_out = 0
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            email = row["email"] or ""
            if "@" not in email or is_subscribed(db, email):
                left_out += 1
                continue
            db.execute("INSERT INTO subscribers (email, name, joined) VALUES (?, ?, ?)", (email, row["name"], stamp(now())))
            imported += 1
    db.commit()
    return imported, left_out


def card(db, email):
    row = db.execute("SELECT * FROM subscribers WHERE email = ?", (email,)).fetchone()
    if row is None:
        raise Unknown(f"no reader {email}")
    word = "active"
    if db.execute("SELECT count(*) FROM bounces WHERE email = ?", (email,)).fetchone()[0] >= BOUNCES:
        word = "blocked"
    if db.execute("SELECT 1 FROM unsubscribed WHERE email = ?", (email,)).fetchone():
        word = "gone"
    received = db.execute("SELECT count(*) FROM messages WHERE subscriber = ? AND state = 'sent'", (row["id"],)).fetchone()[0]
    return f"{email}  {word}  since {row['joined'][:10]}  received {received}"


def month(db, name):
    datetime.strptime(name, "%Y-%m")
    lines = []
    for row in db.execute("SELECT * FROM newsletters ORDER BY coalesce(planned, created), id").fetchall():
        moment = row["planned"] or row["created"]
        if moment.startswith(name):
            found = counts(db, row["id"])
            lines.append(f"{row['id']}  {moment[:10]} {moment[11:16]}  {row['subject']}  sent {found['sent']}  failed {found['failed']}")
    return lines
