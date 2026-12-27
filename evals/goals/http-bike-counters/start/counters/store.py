import sqlite3
import threading

from . import times

SCHEMA = """
CREATE TABLE IF NOT EXISTS counters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    zone TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    counter_id INTEGER NOT NULL REFERENCES counters(id),
    boot TEXT,
    seq INTEGER NOT NULL,
    at INTEGER NOT NULL,
    count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS hours (
    counter_id INTEGER NOT NULL REFERENCES counters(id),
    day TEXT NOT NULL,
    hour INTEGER NOT NULL,
    count INTEGER NOT NULL,
    PRIMARY KEY (counter_id, day, hour)
);
CREATE TABLE IF NOT EXISTS rolled (
    counter_id INTEGER PRIMARY KEY REFERENCES counters(id),
    until INTEGER NOT NULL
);
"""
KEEP_SECONDS = 30 * 24 * 3600


class NotFound(Exception):
    pass


class Store:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        with self.lock:
            self.db.close()

    def add_counter(self, name, zone):
        with self.lock, self.db:
            cursor = self.db.execute("INSERT INTO counters (name, zone) VALUES (?, ?)", (name, zone))
            return self.counter(cursor.lastrowid)

    def counter(self, counter_id):
        with self.lock:
            row = self.db.execute("SELECT * FROM counters WHERE id = ?", (counter_id,)).fetchone()
        if row is None:
            raise NotFound
        return dict(row)

    def add_readings(self, counter_id, boot, readings):
        with self.lock, self.db:
            self.counter(counter_id)
            self.db.executemany("INSERT INTO readings (counter_id, boot, seq, at, count) VALUES (?, ?, ?, ?, ?)",
                                [(counter_id, boot, reading["seq"], reading["at"], reading["count"])
                                 for reading in readings])

    def roll(self):
        with self.lock:
            for counter in self.db.execute("SELECT * FROM counters").fetchall():
                self.roll_counter(counter["id"], counter["zone"])
            with self.db:
                self.db.execute("DELETE FROM readings WHERE at < ?", (times.now() - KEEP_SECONDS,))

    def roll_counter(self, counter_id, zone):
        row = self.db.execute("SELECT until FROM rolled WHERE counter_id = ?", (counter_id,)).fetchone()
        until = row["until"] if row else 0
        fresh = self.db.execute("SELECT at, count FROM readings WHERE counter_id = ? AND at > ? ORDER BY at",
                                (counter_id, until)).fetchall()
        for reading in fresh:
            day, hour = times.local_hour(reading["at"], zone)
            with self.db:
                self.db.execute("INSERT INTO hours VALUES (?, ?, ?, ?) ON CONFLICT (counter_id, day, hour) "
                                "DO UPDATE SET count = count + excluded.count",
                                (counter_id, day, hour, reading["count"]))
        if fresh:
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO rolled VALUES (?, ?)", (counter_id, fresh[-1]["at"]))

    def day(self, counter_id, day):
        with self.lock:
            self.counter(counter_id)
            rows = self.db.execute("SELECT hour, count FROM hours WHERE counter_id = ? AND day = ? AND count > 0 "
                                   "ORDER BY hour", (counter_id, day)).fetchall()
        return {str(row["hour"]): row["count"] for row in rows}

    def total(self, counter_id, first, last):
        with self.lock:
            self.counter(counter_id)
            return self.db.execute("SELECT COALESCE(SUM(count), 0) FROM hours WHERE counter_id = ? "
                                   "AND day BETWEEN ? AND ?", (counter_id, first, last)).fetchone()[0]
