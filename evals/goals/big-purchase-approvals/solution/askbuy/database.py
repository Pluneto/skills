import os
import sqlite3
from contextlib import contextmanager

from .errors import AskError

VERSION_1 = """
CREATE TABLE people (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    role TEXT NOT NULL,
    team TEXT NOT NULL COLLATE NOCASE,
    gone INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL REFERENCES people (id),
    team TEXT NOT NULL COLLATE NOCASE,
    title TEXT NOT NULL,
    cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    asked TEXT NOT NULL,
    decided TEXT,
    approved_by TEXT,
    price INTEGER
);
"""

VERSION_2 = """
CREATE TABLE decisions (
    id INTEGER PRIMARY KEY,
    request_id INTEGER NOT NULL REFERENCES requests (id),
    person_id INTEGER NOT NULL REFERENCES people (id),
    kind TEXT NOT NULL,
    day TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT ''
);
INSERT INTO decisions (request_id, person_id, kind, day)
    SELECT r.id, p.id, 'approve', coalesce(r.decided, r.asked) FROM requests r JOIN people p ON p.name = r.approved_by
    ORDER BY r.id;
ALTER TABLE requests DROP COLUMN approved_by;
ALTER TABLE requests DROP COLUMN decided;
CREATE TABLE log (
    id INTEGER PRIMARY KEY,
    day TEXT NOT NULL,
    person TEXT NOT NULL,
    what TEXT NOT NULL,
    request_id INTEGER
);
"""

VERSION_3 = """
ALTER TABLE decisions ADD COLUMN step TEXT;
ALTER TABLE decisions ADD COLUMN for_id INTEGER REFERENCES people (id);
CREATE TABLE deputies (
    id INTEGER PRIMARY KEY,
    person_id INTEGER NOT NULL REFERENCES people (id),
    deputy_id INTEGER NOT NULL REFERENCES people (id),
    first TEXT NOT NULL,
    last TEXT NOT NULL
);
CREATE TABLE budgets (
    team TEXT NOT NULL COLLATE NOCASE,
    year TEXT NOT NULL,
    cents INTEGER NOT NULL,
    PRIMARY KEY (team, year)
);
"""

UPGRADES = [VERSION_1, VERSION_2, VERSION_3]


def path():
    return os.environ.get("ASKBUY_DB", "askbuy.db")


def run_script(con, script):
    for statement in script.split(";\n"):
        if statement.strip():
            con.execute(statement)


def upgrade(con):
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version > len(UPGRADES):
        raise AskError(f"{path()} belongs to a newer askbuy")
    if version == len(UPGRADES):
        return
    con.execute("BEGIN IMMEDIATE")
    try:
        version = con.execute("PRAGMA user_version").fetchone()[0]
        for script in UPGRADES[version:]:
            run_script(con, script)
        con.execute(f"PRAGMA user_version = {len(UPGRADES)}")
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise


def connect():
    con = sqlite3.connect(path(), timeout=30, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        upgrade(con)
        con.execute("PRAGMA foreign_keys = ON")
    except BaseException:
        con.close()
        raise
    return con


@contextmanager
def changing(con):
    con.execute("BEGIN IMMEDIATE")
    try:
        yield
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
