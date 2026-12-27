import sqlite3
import threading
from contextlib import contextmanager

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
"""
SAME_READING = "counter_id = ? AND COALESCE(boot, '') = ? AND seq = ?"
KEEP_SECONDS = 30 * 24 * 3600


class NotFound(Exception):
    pass


class Store:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self._upgrade()

    @contextmanager
    def change(self):
        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def _upgrade(self):
        with self.change():
            if not self._has("index", "one_reading"):
                self.db.execute("DELETE FROM readings WHERE id NOT IN (SELECT MAX(id) FROM readings "
                                "GROUP BY counter_id, COALESCE(boot, ''), seq)")
                self.db.execute("CREATE UNIQUE INDEX one_reading ON readings (counter_id, COALESCE(boot, ''), seq)")
            if self._has("table", "rolled"):
                fresh = self.db.execute("SELECT readings.*, zone FROM readings JOIN counters ON counters.id = counter_id "
                                        "LEFT JOIN rolled USING (counter_id) WHERE at > COALESCE(until, 0)").fetchall()
                for reading in fresh:
                    self._count(reading["counter_id"], reading["zone"], reading["at"], reading["count"])
                self.db.execute("DROP TABLE rolled")

    def _has(self, kind, name):
        return self.db.execute("SELECT 1 FROM sqlite_master WHERE type = ? AND name = ?", (kind, name)).fetchone()

    def _count(self, counter_id, zone, at, count):
        day, hour = times.local_hour(at, zone)
        self.db.execute("INSERT INTO hours VALUES (?, ?, ?, ?) ON CONFLICT (counter_id, day, hour) "
                        "DO UPDATE SET count = count + excluded.count", (counter_id, day, hour, count))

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
        with self.change():
            zone = self.counter(counter_id)["zone"]
            for reading in readings:
                self._add_reading(counter_id, zone, boot, reading["seq"], reading["at"], reading["count"])

    def _add_reading(self, counter_id, zone, boot, seq, at, count):
        old = self.db.execute(f"SELECT id, at, count FROM readings WHERE {SAME_READING}",
                              (counter_id, boot or "", seq)).fetchone()
        if old is None:
            self.db.execute("INSERT INTO readings (counter_id, boot, seq, at, count) VALUES (?, ?, ?, ?, ?)",
                            (counter_id, boot, seq, at, count))
        else:
            self._count(counter_id, zone, old["at"], -old["count"])
            self.db.execute("UPDATE readings SET at = ?, count = ? WHERE id = ?", (at, count, old["id"]))
        self._count(counter_id, zone, at, count)

    def delete_old_readings(self):
        with self.change():
            self.db.execute("DELETE FROM readings WHERE at < ?", (times.now() - KEEP_SECONDS,))

    def repair(self):
        with self.change():
            counters = self.db.execute("SELECT id, zone FROM counters").fetchall()
            return sum(self._repair_counter(counter["id"], counter["zone"]) for counter in counters)

    def _repair_counter(self, counter_id, zone):
        right = {}
        for reading in self.db.execute("SELECT at, count FROM readings WHERE counter_id = ?", (counter_id,)):
            hour = times.local_hour(reading["at"], zone)
            right[hour] = right.get(hour, 0) + reading["count"]
        shown = {(row["day"], row["hour"]): row["count"] for row in
                 self.db.execute("SELECT day, hour, count FROM hours WHERE counter_id = ?", (counter_id,))}
        kept_from = times.now() - KEEP_SECONDS
        wrong = [hour for hour in right.keys() | shown.keys() if right.get(hour, 0) != shown.get(hour, 0)
                 and times.start_of_hour(*hour, zone) >= kept_from]
        self.db.executemany("INSERT OR REPLACE INTO hours VALUES (?, ?, ?, ?)",
                            [(counter_id, *hour, right.get(hour, 0)) for hour in wrong])
        return len(wrong)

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
