import json
import os
import sqlite3
import time
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    command TEXT NOT NULL,
    folder TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    exit_code INTEGER,
    added_at REAL NOT NULL,
    started_at REAL,
    finished_at REAL
);
CREATE TABLE IF NOT EXISTS output (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    data BLOB NOT NULL
);
"""
SHOWN = ("id", "name", "command", "status", "exit_code", "added_at", "started_at", "finished_at")


class UnknownJob(Exception):
    pass


class Queue:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def _job(self, db, job_id):
        row = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise UnknownJob(job_id)
        return {**row, "command": json.loads(row["command"])}

    def add(self, command, name=None):
        with self.connect() as db:
            cursor = db.execute("INSERT INTO jobs (name, command, folder, added_at) VALUES (?, ?, ?, ?)",
                                (name or " ".join(command), json.dumps(command), os.getcwd(), time.time()))
            return cursor.lastrowid

    def jobs(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT id, status, name FROM jobs ORDER BY id")]

    def show(self, job_id):
        with self.connect() as db:
            job = self._job(db, job_id)
        return {field: job[field] for field in SHOWN}

    def claim(self):
        with self.connect() as db:
            row = db.execute("SELECT id FROM jobs WHERE status = 'queued' ORDER BY id LIMIT 1").fetchone()
            if row is None:
                return None
            db.execute("UPDATE jobs SET status = 'running', started_at = ? WHERE id = ?", (time.time(), row["id"]))
            return self._job(db, row["id"])

    def finish(self, job_id, exit_code):
        with self.connect() as db:
            db.execute("UPDATE jobs SET status = ?, exit_code = ?, finished_at = ? WHERE id = ?",
                       ("failed" if exit_code else "done", exit_code, time.time(), job_id))

    def unfinished(self):
        with self.connect() as db:
            return db.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued', 'running')").fetchone()[0]

    def write_output(self, job_id, data):
        with self.connect() as db:
            db.execute("INSERT INTO output (job_id, data) VALUES (?, ?)", (job_id, data))

    def output(self, job_id):
        with self.connect() as db:
            self._job(db, job_id)
            rows = db.execute("SELECT data FROM output WHERE job_id = ? ORDER BY id", (job_id,))
            return b"".join(row["data"] for row in rows)
