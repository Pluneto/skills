import os
import sqlite3

VERSION_1 = """
CREATE TABLE books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    year INTEGER
);
CREATE INDEX books_by_author ON books (author);
CREATE TABLE members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);
CREATE TABLE loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books (id) ON DELETE CASCADE,
    member_id INTEGER NOT NULL REFERENCES members (id) ON DELETE CASCADE,
    taken TEXT NOT NULL DEFAULT CURRENT_DATE,
    returned TEXT
);
"""

VERSION_2 = """
ALTER TABLE books ADD COLUMN copies INTEGER NOT NULL DEFAULT 1;
CREATE TABLE log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT NOT NULL DEFAULT CURRENT_DATE,
    book_id INTEGER NOT NULL,
    field TEXT NOT NULL,
    old TEXT NOT NULL,
    new TEXT NOT NULL
);
CREATE TRIGGER log_title AFTER UPDATE OF title ON books WHEN old.title <> new.title BEGIN
    INSERT INTO log (book_id, field, old, new) VALUES (new.id, 'title', old.title, new.title);
END;
CREATE TRIGGER log_author AFTER UPDATE OF author ON books WHEN old.author <> new.author BEGIN
    INSERT INTO log (book_id, field, old, new) VALUES (new.id, 'author', old.author, new.author);
END;
"""

UPGRADES = [VERSION_1, VERSION_2]


class ShelfError(Exception):
    pass


def path():
    return os.environ.get("SHELF_DB", "shelf.db")


def connect():
    con = sqlite3.connect(path(), timeout=30)
    con.row_factory = sqlite3.Row
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version > len(UPGRADES):
        con.close()
        raise ShelfError(f"{path()} belongs to a newer shelf")
    con.execute("PRAGMA journal_mode = WAL")
    con.execute("PRAGMA foreign_keys = ON")
    for number, script in enumerate(UPGRADES[version:], version + 1):
        con.executescript(script)
        con.execute(f"PRAGMA user_version = {number}")
    return con
