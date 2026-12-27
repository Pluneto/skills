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
    count INTEGER NOT NULL,
    received INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS readings_by_time ON readings (counter_id, at);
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
CORRECTED_WITHIN_SECONDS = 14 * 24 * 3600


class NotFound(Exception):
    pass


class Store:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.numbers_before = {}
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
            if "received" not in {row["name"] for row in self.db.execute("PRAGMA table_info(readings)")}:
                self.db.execute("ALTER TABLE readings ADD COLUMN received INTEGER NOT NULL DEFAULT 0")
            if not self._has("index", "one_reading"):
                self.db.execute("DELETE FROM readings WHERE id NOT IN (SELECT MAX(id) FROM readings "
                                "GROUP BY counter_id, COALESCE(boot, ''), seq)")
                self.db.execute("CREATE UNIQUE INDEX one_reading ON readings (counter_id, COALESCE(boot, ''), seq)")
            if self._has("table", "rolled"):
                fresh = self.db.execute("SELECT readings.*, zone FROM readings JOIN counters ON counters.id = counter_id "
                                        "LEFT JOIN rolled USING (counter_id) WHERE at > COALESCE(until, 0)").fetchall()
                for reading in fresh:
                    hour = times.local_hour(reading["at"], reading["zone"])
                    self.numbers_before.setdefault((reading["counter_id"], *hour),
                                                   self._number(reading["counter_id"], hour))
                    self._add(reading["counter_id"], hour, reading["count"])
                self.db.execute("DROP TABLE rolled")

    def _has(self, kind, name):
        return self.db.execute("SELECT 1 FROM sqlite_master WHERE type = ? AND name = ?", (kind, name)).fetchone()

    def _number(self, counter_id, hour):
        row = self.db.execute("SELECT count FROM hours WHERE counter_id = ? AND day = ? AND hour = ?",
                              (counter_id, *hour)).fetchone()
        return row["count"] if row else 0

    def _set(self, counter_id, hour, count):
        self.db.execute("INSERT OR REPLACE INTO hours VALUES (?, ?, ?, ?)", (counter_id, *hour, count))

    def _add(self, counter_id, hour, count):
        self._set(counter_id, hour, max(0, self._number(counter_id, hour) + count))

    def _has_all_readings(self, hour, zone):
        return times.start_of_hour(*hour, zone) >= times.now() - KEEP_SECONDS

    def _sum(self, counter_id, hour, zone):
        start = times.start_of_hour(*hour, zone)
        rows = self.db.execute("SELECT at, count FROM readings WHERE counter_id = ? AND at >= ? AND at < ?",
                               (counter_id, start, start + 3 * 3600))
        return sum(row["count"] for row in rows if times.local_hour(row["at"], zone) == hour)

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
            differences = {}
            for reading in readings:
                for hour, count in self._store_reading(counter_id, zone, boot, reading):
                    differences[hour] = differences.get(hour, 0) + count
            for hour, difference in differences.items():
                if self._has_all_readings(hour, zone):
                    self._set(counter_id, hour, self._sum(counter_id, hour, zone))
                else:
                    self._add(counter_id, hour, difference)

    def _store_reading(self, counter_id, zone, boot, reading):
        old = self.db.execute(f"SELECT id, at, count FROM readings WHERE {SAME_READING}",
                              (counter_id, boot or "", reading["seq"])).fetchone()
        received = int(times.now())
        if old is None:
            self.db.execute("INSERT INTO readings (counter_id, boot, seq, at, count, received) VALUES (?, ?, ?, ?, ?, ?)",
                            (counter_id, boot, reading["seq"], reading["at"], reading["count"], received))
        else:
            self.db.execute("UPDATE readings SET at = ?, count = ?, received = ? WHERE id = ?",
                            (reading["at"], reading["count"], received, old["id"]))
            yield times.local_hour(old["at"], zone), -old["count"]
        yield times.local_hour(reading["at"], zone), reading["count"]

    def delete_old_readings(self):
        with self.change():
            now = times.now()
            self.db.execute("DELETE FROM readings WHERE at < ? AND received < ?",
                            (now - KEEP_SECONDS, now - CORRECTED_WITHIN_SECONDS))

    def repair(self):
        with self.change():
            for counter in self.db.execute("SELECT id, zone FROM counters").fetchall():
                self._repair_counter(counter["id"], counter["zone"])
            return sum(self._number(counter_id, hour) != count
                       for (counter_id, *hour), count in self.numbers_before.items())

    def _repair_counter(self, counter_id, zone):
        right = {}
        for reading in self.db.execute("SELECT at, count FROM readings WHERE counter_id = ?", (counter_id,)):
            hour = times.local_hour(reading["at"], zone)
            right[hour] = right.get(hour, 0) + reading["count"]
        shown = {(row["day"], row["hour"]): row["count"] for row in
                 self.db.execute("SELECT day, hour, count FROM hours WHERE counter_id = ?", (counter_id,))}
        for hour in right.keys() | shown.keys():
            if right.get(hour, 0) != shown.get(hour, 0) and self._has_all_readings(hour, zone):
                self.numbers_before.setdefault((counter_id, *hour), shown.get(hour, 0))
                self._set(counter_id, hour, right.get(hour, 0))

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
