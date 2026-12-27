import math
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
CREATE TABLE IF NOT EXISTS recent (
    customer TEXT NOT NULL,
    at REAL NOT NULL,
    lookups INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS recent_by_customer ON recent (customer, at);
"""
WINDOW = 60


class TooLarge(Exception):
    pass


class OverLimit(Exception):
    def __init__(self, code, wait):
        super().__init__(code)
        self.code = code
        self.wait = wait


class Usage:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def add(self, customer, lookups, per_minute=None, per_day=None):
        with self.lock, self.db:
            now = clock.now()
            day = clock.billing_day(now)
            if any(limit is not None and lookups > limit for limit in (per_minute, per_day)):
                raise TooLarge
            free_at = self._minute_free_at(customer, lookups, per_minute, now)
            if per_day is not None and self._on(customer, day) + lookups > per_day:
                raise OverLimit("daily_limit", math.ceil(max(free_at, clock.next_billing_day(now)) - now))
            if free_at > now:
                raise OverLimit("rate_limited", math.ceil(free_at - now))
            self.db.execute("INSERT INTO usage VALUES (?, ?, ?) "
                            "ON CONFLICT (customer, day) DO UPDATE SET lookups = lookups + excluded.lookups",
                            (customer, day, lookups))
            self.db.execute("DELETE FROM recent WHERE at + ? <= ?", (WINDOW, now))
            self.db.execute("INSERT INTO recent VALUES (?, ?, ?)", (customer, now, lookups))

    def _recent(self, customer, now):
        return self.db.execute("SELECT at, lookups FROM recent WHERE customer = ? AND at + ? > ? ORDER BY at",
                               (customer, WINDOW, now)).fetchall()

    def _minute_free_at(self, customer, lookups, per_minute, now):
        if per_minute is None:
            return now
        recent = self._recent(customer, now)
        over = sum(count for _, count in recent) + lookups - per_minute
        free_at = now
        for at, count in recent:
            if over <= 0:
                break
            over -= count
            free_at = at + WINDOW
        return free_at

    def remaining(self, customer, per_minute, per_day):
        with self.lock:
            now = clock.now()
            left = per_minute - sum(count for _, count in self._recent(customer, now))
            if per_day is not None:
                left = min(left, per_day - self._on(customer, clock.billing_day(now)))
        return max(left, 0)

    def on(self, customer, day):
        with self.lock:
            return self._on(customer, day)

    def _on(self, customer, day):
        row = self.db.execute("SELECT lookups FROM usage WHERE customer = ? AND day = ?", (customer, day)).fetchone()
        return row[0] if row else 0
