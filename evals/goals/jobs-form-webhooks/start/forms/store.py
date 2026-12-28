import json
import sqlite3
import threading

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
    active INTEGER NOT NULL DEFAULT 1
);
"""


class NotFound(Exception):
    pass


class Store:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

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
            return self.submission(cursor.lastrowid)

    def submission(self, submission_id):
        with self.lock:
            row = self._get("submissions", submission_id)
        return {"id": row["id"], "form_id": row["form_id"], "values": json.loads(row["data"])}

    def erase_submission(self, submission_id):
        with self.lock, self.db:
            self._get("submissions", submission_id)
            self.db.execute("DELETE FROM submissions WHERE id = ?", (submission_id,))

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
            hook = {**self._get("hooks", hook_id), **changes}
            self.db.execute("UPDATE hooks SET url = :url, secret = :secret, active = :active WHERE id = :id", hook)
            return self._get("hooks", hook_id)

    def active_hooks(self, form_id):
        with self.lock:
            rows = self.db.execute("SELECT * FROM hooks WHERE form_id = ? AND active ORDER BY id", (form_id,))
            return [dict(row) for row in rows]
