import sqlite3

TABLES = """
CREATE TABLE IF NOT EXISTS fabrics (code TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prices (id INTEGER PRIMARY KEY, fabric TEXT NOT NULL, day TEXT NOT NULL, cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rolls (id INTEGER PRIMARY KEY, fabric TEXT NOT NULL, cm INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, number TEXT NOT NULL, email TEXT, day TEXT NOT NULL,
                                   state TEXT NOT NULL, closed TEXT);
CREATE TABLE IF NOT EXISTS pieces (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, fabric TEXT NOT NULL,
                                   roll INTEGER NOT NULL, cm INTEGER NOT NULL, paid INTEGER);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=30)
    db.row_factory = sqlite3.Row
    db.executescript(TABLES)
    return db
