import sqlite3

TABLES = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS subscribers (id INTEGER PRIMARY KEY, email TEXT NOT NULL, name TEXT, joined TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS unsubscribed (email TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS bounces (email TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS newsletters (id INTEGER PRIMARY KEY, subject TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL,
                                        planned TEXT, finished TEXT);
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, newsletter INTEGER NOT NULL, subscriber INTEGER NOT NULL,
                                     state TEXT NOT NULL DEFAULT 'waiting', tries INTEGER NOT NULL DEFAULT 0, due TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS handovers (id INTEGER PRIMARY KEY, message INTEGER NOT NULL, at TEXT NOT NULL, result INTEGER NOT NULL);
"""
DEFAULTS = {"zone": "Europe/Copenhagen", "limit": "500"}


def connect(path):
    db = sqlite3.connect(path, timeout=60)
    db.row_factory = sqlite3.Row
    db.executescript(TABLES)
    return db


def setting(db, name):
    row = db.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
    return row["value"] if row else DEFAULTS[name]
