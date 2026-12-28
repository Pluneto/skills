def key(name):
    return "".join(name.split()).casefold()


def split(text):
    names = {}
    for part in text.split(";"):
        if part.strip():
            names.setdefault(key(part), part.strip())
    return names


def author_id(con, name):
    con.execute("INSERT INTO authors (name, key) VALUES (?, ?) ON CONFLICT (key) DO NOTHING", (name, key(name)))
    return con.execute("SELECT id FROM authors WHERE key = ?", (key(name),)).fetchone()[0]


def text(con, book):
    return "; ".join(row[0] for row in con.execute(
        "SELECT a.name FROM book_authors w JOIN authors a ON a.id = w.author_id WHERE w.book_id = ?"
        " ORDER BY w.position", (book,)))


def put(con, book, written):
    con.execute("DELETE FROM book_authors WHERE book_id = ?", (book,))
    for position, name in enumerate(split(written).values()):
        con.execute("INSERT INTO book_authors (book_id, position, author_id) VALUES (?, ?, ?)",
                    (book, position, author_id(con, name)))
