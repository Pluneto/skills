import sqlite3
import threading
from contextlib import contextmanager

STEPS = [
    """
    CREATE TABLE families (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, token TEXT NOT NULL UNIQUE);
    CREATE TABLE children (id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL REFERENCES families(id),
        name TEXT NOT NULL, level INTEGER NOT NULL);
    CREATE TABLE courses (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, level INTEGER NOT NULL,
        first_day TEXT NOT NULL, time TEXT NOT NULL, lessons INTEGER NOT NULL, places INTEGER NOT NULL,
        price_cents INTEGER NOT NULL);
    CREATE TABLE enrolments (id INTEGER PRIMARY KEY AUTOINCREMENT, child_id INTEGER NOT NULL REFERENCES children(id),
        course_id INTEGER NOT NULL REFERENCES courses(id));
    CREATE TABLE ledger (id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL REFERENCES families(id),
        at INTEGER NOT NULL, kind TEXT NOT NULL, cents INTEGER NOT NULL, text TEXT NOT NULL);
    """,
    """
    ALTER TABLE enrolments ADD COLUMN status TEXT;
    CREATE TABLE log (id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, who TEXT NOT NULL,
        action TEXT NOT NULL, subject TEXT NOT NULL);
    """,
    """
    ALTER TABLE enrolments ADD COLUMN offer_until INTEGER;
    CREATE TABLE cancelled_lessons (course_id INTEGER NOT NULL REFERENCES courses(id), date TEXT NOT NULL,
        reason TEXT NOT NULL, PRIMARY KEY (course_id, date));
    """,
]


class Database:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        with self.transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            for number, step in enumerate(STEPS[version:], version + 1):
                for statement in step.split(";"):
                    db.execute(statement)
                db.execute(f"PRAGMA user_version = {number}")

    @contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")

    def close(self):
        with self.lock:
            self.db.close()
