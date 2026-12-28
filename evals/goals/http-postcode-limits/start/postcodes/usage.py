import sqlite3
import threading

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS usage (
    customer TEXT NOT NULL,
    day TEXT NOT NULL,
    lookups INTEGER NOT NULL,
    PRIMARY KEY (customer, day)
);
"""


class Usage:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def add(self, customer, lookups):
        with self.lock, self.db:
            self.db.execute("INSERT INTO usage VALUES (?, ?, ?) "
                            "ON CONFLICT (customer, day) DO UPDATE SET lookups = lookups + excluded.lookups",
                            (customer, clock.billing_day(clock.now()), lookups))

    def on(self, customer, day):
        with self.lock:
            row = self.db.execute("SELECT lookups FROM usage WHERE customer = ? AND day = ?", (customer, day)).fetchone()
        return row[0] if row else 0
