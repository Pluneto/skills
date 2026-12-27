import csv
from datetime import datetime
from zoneinfo import ZoneInfo

from .clock import now, parse, stamp
from .database import setting
from .queue import counts
from .readers import Readers, Unknown, plain


def at_office(db, text):
    return parse(text).astimezone(ZoneInfo(setting(db, "zone")))


def import_file(db, path):
    with open(path, newline="", encoding="utf-8-sig") as file:
        rows = [(row["email"] or "", row["name"]) for row in csv.DictReader(file)]
    db.execute("BEGIN IMMEDIATE")
    known, imported = Readers(db), 0
    taken = {*known.rows, *known.left, *(reader for reader in known.bounced if known.is_blocked(reader))}
    for email, name in rows:
        if "@" in email and plain(email) not in taken:
            taken.add(plain(email))
            db.execute("INSERT INTO subscribers (email, name, joined) VALUES (?, ?, ?)", (email, name, stamp(now())))
            imported += 1
    db.commit()
    return imported, len(rows) - imported


def card(db, email):
    known, reader = Readers(db), plain(email)
    if reader not in known.rows:
        raise Unknown(f"no reader {email}")
    word = "gone" if known.has_left(reader) else "blocked" if known.is_blocked(reader) else "active"
    rows = [row for row in db.execute("SELECT * FROM subscribers") if plain(row["email"]) == reader]
    received = {number for row in rows for number, in
                db.execute("SELECT newsletter FROM messages WHERE subscriber = ? AND state = 'sent'", (row["id"],))}
    since = at_office(db, min(row["joined"] for row in rows)).date()
    return f"{email}  {word}  since {since}  received {len(received)}"


def month(db, name):
    wanted = datetime.strptime(name, "%Y-%m")
    lines = []
    for row in db.execute("SELECT * FROM newsletters ORDER BY coalesce(planned, created), id").fetchall():
        moment = at_office(db, row["planned"] or row["created"])
        if (moment.year, moment.month) == (wanted.year, wanted.month):
            found = counts(db, row["id"])
            lines.append(f"{row['id']}  {moment:%Y-%m-%d %H:%M}  {row['subject']}  sent {found['sent']}  failed {found['failed']}")
    return lines
