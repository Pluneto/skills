import csv

from .db import ShelfError


def get(con, number):
    row = con.execute("SELECT * FROM books WHERE id = ?", (number,)).fetchone()
    if row is None:
        raise ShelfError(f"no book {number}")
    return row


def add(con, title, author, year, copies):
    return con.execute("INSERT INTO books (title, author, year, copies) VALUES (?, ?, ?, ?)",
                       (title, author, year, copies)).lastrowid


def edit(con, number, title=None, author=None):
    get(con, number)
    if title is not None:
        con.execute("UPDATE books SET title = ? WHERE id = ?", (title, number))
    if author is not None:
        con.execute("UPDATE books SET author = ? WHERE id = ?", (author, number))


def remove(con, number):
    get(con, number)
    con.execute("DELETE FROM books WHERE id = ?", (number,))


def describe(row):
    text = f"{row['id']:>4}  {row['title']}"
    if row["author"]:
        text += f" - {row['author']}"
    if row["year"]:
        text += f" ({row['year']})"
    return text


def find(con, text):
    like = f"%{text}%"
    for row in con.execute("SELECT * FROM books WHERE title LIKE ? OR author LIKE ? ORDER BY id", (like, like)):
        yield describe(row)


def log(con):
    for row in con.execute("SELECT * FROM log ORDER BY id"):
        yield f"{row['day']}  {row['book_id']:>4}  {row['field']}: {row['old']} -> {row['new']}"


def export(con, file):
    columns = ["id", "title", "author", "year", "copies"]
    with open(file, "w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle)
        out.writerow(columns)
        for row in con.execute("SELECT * FROM books ORDER BY id"):
            out.writerow([row[name] for name in columns])
