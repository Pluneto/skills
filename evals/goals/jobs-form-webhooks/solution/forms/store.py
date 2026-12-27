import json
import sqlite3
import threading

from . import clock

SCHEMA = """
PRAGMA secure_delete = ON;
CREATE TABLE IF NOT EXISTS forms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    fields TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    form_id INTEGER NOT NULL REFERENCES forms(id),
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    form_id INTEGER NOT NULL REFERENCES forms(id),
    url TEXT NOT NULL,
    secret TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    hold_until REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS deliveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hook_id INTEGER NOT NULL REFERENCES hooks(id),
    submission_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting',
    attempts INTEGER NOT NULL DEFAULT 0,
    round_attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at REAL
);
CREATE INDEX IF NOT EXISTS deliveries_by_hook ON deliveries (hook_id);
CREATE INDEX IF NOT EXISTS deliveries_by_status ON deliveries (status, next_attempt_at);
"""


class NotFound(Exception):
    pass


class NotFailed(Exception):
    pass


class Store:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        if "hold_until" not in {row["name"] for row in self.db.execute("PRAGMA table_info(hooks)")}:
            self.db.execute("ALTER TABLE hooks ADD COLUMN hold_until REAL NOT NULL DEFAULT 0")

    def close(self):
        with self.lock:
            self.db.close()

    def _get(self, table, row_id):
        row = self.db.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
        if row is None:
            raise NotFound
        return dict(row)

    def add_form(self, name, fields):
        with self.lock, self.db:
            cursor = self.db.execute("INSERT INTO forms (name, fields) VALUES (?, ?)", (name, json.dumps(fields)))
            return self.form(cursor.lastrowid)

    def form(self, form_id):
        with self.lock:
            form = self._get("forms", form_id)
        return {**form, "fields": json.loads(form["fields"])}

    def add_submission(self, form_id, values):
        with self.lock, self.db:
            cursor = self.db.execute("INSERT INTO submissions (form_id, data) VALUES (?, ?)",
                                     (form_id, json.dumps(values)))
            self.db.execute("INSERT INTO deliveries (hook_id, submission_id, next_attempt_at) "
                            "SELECT id, ?, ? FROM hooks WHERE form_id = ? AND active ORDER BY id",
                            (cursor.lastrowid, clock.now(), form_id))
            return self.submission(cursor.lastrowid)

    def submission(self, submission_id):
        with self.lock:
            row = self._get("submissions", submission_id)
        return {"id": row["id"], "form_id": row["form_id"], "values": json.loads(row["data"])}

    def erase_submission(self, submission_id):
        with self.lock, self.db:
            self._get("submissions", submission_id)
            self.db.execute("DELETE FROM submissions WHERE id = ?", (submission_id,))
            self.db.execute("UPDATE deliveries SET status = 'cancelled', next_attempt_at = NULL "
                            "WHERE submission_id = ? AND status IN ('waiting', 'failed')", (submission_id,))

    def add_hook(self, form_id, url, secret):
        with self.lock, self.db:
            self._get("forms", form_id)
            cursor = self.db.execute("INSERT INTO hooks (form_id, url, secret) VALUES (?, ?, ?)",
                                     (form_id, url, secret))
            return self._get("hooks", cursor.lastrowid)

    def hook(self, hook_id):
        with self.lock:
            return self._get("hooks", hook_id)

    def change_hook(self, hook_id, changes):
        with self.lock, self.db:
            old = self._get("hooks", hook_id)
            hook = {**old, **changes}
            if hook["url"] != old["url"]:
                hook["hold_until"] = 0
            self.db.execute("UPDATE hooks SET url = :url, secret = :secret, active = :active, hold_until = :hold_until "
                            "WHERE id = :id", hook)
            return self._get("hooks", hook_id)

    def deliveries(self, hook_id):
        with self.lock:
            hold_until = self._get("hooks", hook_id)["hold_until"]
            rows = self.db.execute("SELECT id, submission_id, status, attempts, MAX(next_attempt_at, ?) AS next_attempt_at "
                                   "FROM deliveries WHERE hook_id = ? ORDER BY id", (hold_until, hook_id))
            return [dict(row) for row in rows]

    def due_deliveries(self, now):
        with self.lock:
            rows = self.db.execute("SELECT deliveries.* FROM deliveries JOIN hooks ON hooks.id = hook_id "
                                   "WHERE status = 'waiting' AND next_attempt_at <= ? AND hold_until <= ? AND active "
                                   "ORDER BY next_attempt_at, deliveries.id", (now, now))
            return [dict(row) for row in rows]

    def record_attempt(self, delivery_id, status, next_attempt_at):
        with self.lock, self.db:
            self.db.execute("UPDATE deliveries SET status = ?, next_attempt_at = ?, attempts = attempts + 1, "
                            "round_attempts = round_attempts + 1 WHERE id = ? AND status = 'waiting'",
                            (status, next_attempt_at, delivery_id))

    def hold_hook(self, hook_id, until):
        with self.lock, self.db:
            self.db.execute("UPDATE hooks SET hold_until = MAX(hold_until, ?) WHERE id = ?", (until, hook_id))

    def drop_hook(self, hook_id):
        with self.lock, self.db:
            self.db.execute("UPDATE hooks SET active = 0 WHERE id = ?", (hook_id,))
            self.db.execute("UPDATE deliveries SET status = 'cancelled', next_attempt_at = NULL "
                            "WHERE hook_id = ? AND status = 'waiting'", (hook_id,))

    def retry_delivery(self, delivery_id):
        with self.lock, self.db:
            if self._get("deliveries", delivery_id)["status"] != "failed":
                raise NotFailed
            self.db.execute("UPDATE deliveries SET status = 'waiting', round_attempts = 0, next_attempt_at = ? "
                            "WHERE id = ?", (clock.now(), delivery_id))
