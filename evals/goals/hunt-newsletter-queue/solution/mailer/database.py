import sqlite3
from datetime import timezone
from zoneinfo import ZoneInfo

from .clock import parse, stamp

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
VERSION = 1
DEFAULTS = {"zone": "Europe/Copenhagen", "limit": "500"}


def connect(path):
    db = sqlite3.connect(path, timeout=60)
    db.row_factory = sqlite3.Row
    db.executescript(TABLES)
    if db.execute("PRAGMA user_version").fetchone()[0] < VERSION:
        upgrade(db)
    return db


def upgrade(db):
    db.execute("BEGIN IMMEDIATE")
    if db.execute("PRAGMA user_version").fetchone()[0] < VERSION:
        db.execute("ALTER TABLE messages ADD COLUMN in_hand INTEGER NOT NULL DEFAULT 0")
        zone = ZoneInfo(setting(db, "zone"))
        for row in db.execute("SELECT id, planned FROM newsletters WHERE planned IS NOT NULL").fetchall():
            real = parse(row["planned"]).replace(tzinfo=zone).astimezone(timezone.utc)
            db.execute("UPDATE newsletters SET planned = ? WHERE id = ?", (stamp(real), row["id"]))
        db.execute(f"PRAGMA user_version = {VERSION}")
    db.commit()


def setting(db, name):
    row = db.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
    return row["value"] if row else DEFAULTS[name]
