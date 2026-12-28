import csv

from . import authors
from .db import ShelfError


def get(con, number):
    row = con.execute("SELECT * FROM book_list WHERE id = ?", (number,)).fetchone()
    if row is None:
        raise ShelfError(f"no book {number}")
    return row


def add(con, title, author, year, copies):
    number = con.execute("INSERT INTO books (title, year, copies) VALUES (?, ?, ?)", (title, year, copies)).lastrowid
    authors.put(con, number, author)
    return number


def set_authors(con, number, written):
    old = authors.text(con, number)
    authors.put(con, number, written)
    log_authors(con, number, old)


def log_authors(con, number, old):
    new = authors.text(con, number)
    if new != old:
        con.execute("INSERT INTO log (book_id, field, old, new) VALUES (?, 'author', ?, ?)", (number, old, new))


def rename_author(con, old, new):
    found = con.execute("SELECT id FROM authors WHERE key = ? AND id IN (SELECT author_id FROM book_authors)",
                        (authors.key(old),)).fetchone()
    if found is None:
        raise ShelfError(f"no author {old}")
    if not new.strip() or ";" in new:
        raise ShelfError(f"not an author's name: {new}")
    rows = con.execute("SELECT book_id FROM book_authors WHERE author_id = ? ORDER BY book_id", found).fetchall()
    before = {book: authors.text(con, book) for book, in rows}
    if authors.key(old) == authors.key(new):
        con.execute("UPDATE authors SET name = ? WHERE id = ?", (new.strip(), found[0]))
    for book, written in before.items():
        names = [new if authors.key(name) == authors.key(old) else name for name in written.split("; ")]
        authors.put(con, book, "; ".join(names))
        log_authors(con, book, written)


def author_list(con):
    rows = con.execute("SELECT a.name, count(*) FROM authors a JOIN book_authors w ON w.author_id = a.id GROUP BY a.id")
    for name, count in sorted(rows, key=lambda row: row[0].casefold()):
        yield f"{name}: {count}"


def edit(con, number, title=None, author=None):
    get(con, number)
    if title is not None:
        con.execute("UPDATE books SET title = ? WHERE id = ?", (title, number))
    if author is not None:
        set_authors(con, number, author)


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
    for row in con.execute("SELECT * FROM book_list WHERE title LIKE ? OR author LIKE ? ORDER BY id", (like, like)):
        yield describe(row)


def log(con):
    for row in con.execute("SELECT * FROM log ORDER BY id"):
        yield f"{row['day']}  {row['book_id']:>4}  {row['field']}: {row['old']} -> {row['new']}"


def export(con, file):
    columns = ["id", "title", "author", "year", "copies"]
    with open(file, "w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle)
        out.writerow(columns)
        for row in con.execute("SELECT * FROM book_list ORDER BY id"):
            out.writerow([row[name] for name in columns])
