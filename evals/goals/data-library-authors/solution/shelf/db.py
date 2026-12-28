import os
import sqlite3
import time
from contextlib import closing

from . import authors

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

VERSION_3 = """
CREATE TABLE authors (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    key TEXT NOT NULL UNIQUE
);
CREATE TABLE book_authors (
    book_id INTEGER NOT NULL REFERENCES books (id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    author_id INTEGER NOT NULL REFERENCES authors (id),
    PRIMARY KEY (book_id, author_id)
);
CREATE INDEX book_authors_by_author ON book_authors (author_id);
"""

DROP_AUTHOR = """
DROP TRIGGER log_author;
DROP INDEX books_by_author;
ALTER TABLE books DROP COLUMN author;
CREATE VIEW book_list AS SELECT b.*, coalesce((SELECT group_concat(name, '; ') FROM (
    SELECT a.name FROM book_authors w JOIN authors a ON a.id = w.author_id WHERE w.book_id = b.id
    ORDER BY w.position)), '') AS author FROM books b;
"""


class ShelfError(Exception):
    pass


def path():
    return os.environ.get("SHELF_DB", "shelf.db")


def script(con, text):
    statement = ""
    for line in text.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            con.execute(statement)
            statement = ""


def move_authors(con):
    script(con, VERSION_3)
    for book, written in con.execute("SELECT id, author FROM books ORDER BY id").fetchall():
        authors.put(con, book, written)
    script(con, DROP_AUTHOR)


UPGRADES = [lambda con: script(con, VERSION_1), lambda con: script(con, VERSION_2), move_authors]


def version_of(con):
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version > len(UPGRADES):
        raise ShelfError(f"{path()} belongs to a newer shelf")
    return version


def back_up(version):
    target = f"{path()}.v{version}.bak"
    temp = f"{target}.{os.getpid()}"
    try:
        with closing(sqlite3.connect(path(), timeout=30)) as source, closing(sqlite3.connect(temp)) as copy:
            source.backup(copy)
        os.replace(temp, target)
    except (OSError, sqlite3.Error) as error:
        if os.path.exists(temp):
            os.unlink(temp)
        raise ShelfError(f"no upgrade, because {target} can't be written: {error}")


def upgrade(con):
    con.execute("BEGIN IMMEDIATE")
    try:
        version = version_of(con)
        if 0 < version < len(UPGRADES):
            back_up(version)
        for step in UPGRADES[version:]:
            step(con)
        con.execute(f"PRAGMA user_version = {len(UPGRADES)}")
        con.execute("COMMIT")
    except BaseException:
        con.rollback()
        raise


def use_wal(con):
    end = time.monotonic() + 30
    while con.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
        try:
            con.execute("PRAGMA journal_mode = WAL")
        except sqlite3.OperationalError:
            if time.monotonic() > end:
                raise
            time.sleep(0.02)


def connect():
    con = sqlite3.connect(path(), timeout=30)
    try:
        con.row_factory = sqlite3.Row
        if version_of(con) < len(UPGRADES):
            upgrade(con)
        use_wal(con)
        con.execute("PRAGMA foreign_keys = ON")
    except BaseException:
        con.close()
        raise
    return con
