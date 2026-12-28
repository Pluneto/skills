import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .names import levels, shown

TABLES = """
CREATE TABLE places (id INTEGER PRIMARY KEY, parent INTEGER NOT NULL, name TEXT NOT NULL, key TEXT NOT NULL, capacity INTEGER,
                     UNIQUE (parent, key));
CREATE TABLE objects (id INTEGER PRIMARY KEY, number TEXT NOT NULL, key TEXT NOT NULL, title TEXT NOT NULL,
                      place INTEGER NOT NULL REFERENCES places, size INTEGER NOT NULL, borrower TEXT, until TEXT, taken_over TEXT);
CREATE INDEX objects_by_key ON objects (key);
CREATE INDEX objects_by_place ON objects (place);
CREATE TABLE changes (id INTEGER PRIMARY KEY, object INTEGER NOT NULL REFERENCES objects, at TEXT NOT NULL, by TEXT,
                      from_place TEXT, to_place TEXT NOT NULL, why TEXT NOT NULL);
CREATE INDEX changes_by_object ON changes (object);
"""


def loan_of(entry):
    loan = entry.get("loan")
    if isinstance(loan, str):
        to, _, until = loan.rpartition(" until ")
        return to, until
    return (loan["to"], loan["until"]) if loan else (None, None)


def ensure_place(db, path):
    parent, names = 0, []
    for name in levels(path):
        db.execute("INSERT OR IGNORE INTO places (parent, name, key) VALUES (?, ?, ?)", (parent, name, name.casefold()))
        parent, name = db.execute("SELECT id, name FROM places WHERE parent = ? AND key = ?", (parent, name.casefold())).fetchone()
        names.append(name)
    return parent, shown(names)


def take_over(db, data):
    for entry in data.get("places") or []:
        place, _ = ensure_place(db, entry["place"])
        if entry.get("capacity") is not None:
            db.execute("UPDATE places SET capacity = ? WHERE id = ?", (entry["capacity"], place))
    for entry in data.get("objects") or []:
        place, path = ensure_place(db, entry["place"])
        db.execute("INSERT INTO objects (number, key, title, place, size, borrower, until, taken_over) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (entry["id"], entry["id"].casefold(), entry["title"], place, entry.get("size", 1), *loan_of(entry), path))


class Store:
    def __init__(self, path):
        self.json_path = Path(path)
        self.path = self.json_path.with_suffix(".db")
        self.ready = False

    def _prepare(self, db):
        if self.ready:
            return
        if not self._has_tables(db):
            data = self._read_json()
            db.execute("BEGIN EXCLUSIVE")
            if not self._has_tables(db):
                for statement in TABLES.split(";"):
                    db.execute(statement)
                take_over(db, data)
            db.execute("COMMIT")
        self.ready = True

    def _has_tables(self, db):
        return db.execute("SELECT 1 FROM sqlite_master WHERE name = 'changes'").fetchone() is not None

    def _read_json(self):
        return json.loads(self.json_path.read_text(encoding="utf-8")) if self.json_path.exists() else {}

    @contextmanager
    def _open(self, begin):
        if not self.path.exists():
            self.ready = False
            self._read_json()
        db = sqlite3.connect(self.path, timeout=60, isolation_level=None)
        try:
            self._prepare(db)
            db.execute(begin)
            yield db
            db.execute("COMMIT")
        finally:
            db.close()

    def reading(self):
        return self._open("BEGIN")

    def changing(self):
        return self._open("BEGIN IMMEDIATE")
