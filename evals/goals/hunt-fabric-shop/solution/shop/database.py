import sqlite3
from contextlib import contextmanager

from .amounts import STEP

TABLES = """
CREATE TABLE IF NOT EXISTS fabrics (code TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prices (id INTEGER PRIMARY KEY, fabric TEXT NOT NULL, day TEXT NOT NULL, cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rolls (id INTEGER PRIMARY KEY, fabric TEXT NOT NULL, cm INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, number TEXT NOT NULL, email TEXT, day TEXT NOT NULL,
                                   state TEXT NOT NULL, closed TEXT);
CREATE TABLE IF NOT EXISTS pieces (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, fabric TEXT NOT NULL,
                                   roll INTEGER NOT NULL, cm INTEGER NOT NULL, paid INTEGER);
"""
VERSION = 1


def version(db):
    return db.execute("PRAGMA user_version").fetchone()[0]


def connect(path):
    db = sqlite3.connect(path, timeout=30, isolation_level=None)
    db.row_factory = sqlite3.Row
    if version(db) < VERSION:
        db.executescript(TABLES)
        with changing(db):
            if version(db) < VERSION:
                upgrade(db)
    return db


@contextmanager
def changing(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def next_number(db, year):
    used = [int(row["number"][5:]) for row in db.execute("SELECT number FROM orders WHERE number LIKE ?", (f"{year}-%",))]
    return f"{year}-{max(used, default=0) + 1:04}"


def upgrade(db):
    db.execute("ALTER TABLE rolls ADD COLUMN removed INTEGER NOT NULL DEFAULT 0")
    db.execute("UPDATE rolls SET cm = (cm + ?) / ? * ?", (STEP // 2, STEP, STEP))
    db.execute("ALTER TABLE orders ADD COLUMN old_number TEXT")
    db.execute("ALTER TABLE orders ADD COLUMN cancelled TEXT")
    db.execute("CREATE TABLE changes (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, day TEXT NOT NULL, line INTEGER NOT NULL, "
               "old_cm INTEGER NOT NULL, new_cm INTEGER NOT NULL)")
    seen = set()
    for row in db.execute("SELECT id, number FROM orders ORDER BY id").fetchall():
        if row["number"] in seen:
            db.execute("UPDATE orders SET old_number = number, number = ? WHERE id = ?", (next_number(db, row["number"][:4]), row["id"]))
        seen.add(row["number"])
    db.execute("CREATE UNIQUE INDEX one_order_for_a_number ON orders (number)")
    db.execute(f"PRAGMA user_version = {VERSION}")
