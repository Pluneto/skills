import sqlite3

from . import books
from .db import ShelfError


def join(con, name, email):
    try:
        con.execute("INSERT INTO members (name, email) VALUES (?, ?)", (name, email))
    except sqlite3.IntegrityError:
        raise ShelfError(f"{email} is a member already")


def member(con, email):
    row = con.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()
    if row is None:
        raise ShelfError(f"no member {email}")
    return row


def lend(con, number, email):
    book = books.get(con, number)
    person = member(con, email)
    out = con.execute("SELECT count(*) FROM loans WHERE book_id = ? AND returned IS NULL", (number,)).fetchone()[0]
    if out >= book["copies"]:
        raise ShelfError(f"no copy of {number} left")
    con.execute("INSERT INTO loans (book_id, member_id) VALUES (?, ?)", (number, person["id"]))


def back(con, number, email):
    done = con.execute("UPDATE loans SET returned = CURRENT_DATE WHERE id = (SELECT min(id) FROM loans"
                       " WHERE book_id = ? AND member_id = ? AND returned IS NULL)", (number, member(con, email)["id"]))
    if not done.rowcount:
        raise ShelfError(f"{email} does not have {number}")


def listing(con):
    for row in con.execute("SELECT b.*, m.name, l.taken FROM loans l JOIN book_list b ON b.id = l.book_id"
                           " JOIN members m ON m.id = l.member_id WHERE l.returned IS NULL ORDER BY l.id"):
        yield f"{books.describe(row)}: {row['name']} since {row['taken']}"
