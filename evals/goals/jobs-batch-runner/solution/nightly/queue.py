import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager

from .processes import stop_run

TABLES = (
    """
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
)
""",
    """
CREATE TABLE IF NOT EXISTS output (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    data BLOB NOT NULL
)
""",
    """
CREATE TABLE IF NOT EXISTS needs (
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    needed_id INTEGER NOT NULL REFERENCES jobs(id),
    PRIMARY KEY (job_id, needed_id)
)
""",
)
NEW_COLUMNS = {
    "retries": "INTEGER NOT NULL DEFAULT 0",
    "retry_wait": "REAL NOT NULL DEFAULT 60",
    "tries": "INTEGER NOT NULL DEFAULT 0",
    "failures": "INTEGER NOT NULL DEFAULT 0",
    "lost": "INTEGER NOT NULL DEFAULT 0",
    "not_before": "REAL NOT NULL DEFAULT 0",
    "run": "TEXT",
    "lease_until": "REAL",
}
MAX_LOST = 3
SHOWN = ("id", "name", "command", "status", "exit_code", "added_at", "started_at", "finished_at",
         "tries")


class UnknownJob(Exception):
    pass


class Ended(Exception):
    pass


class Queue:
    def __init__(self, path):
        self.path = path
        with self.change() as db:
            for table in TABLES:
                db.execute(table)
            present = {row["name"] for row in db.execute("PRAGMA table_info(jobs)")}
            for column, kind in NEW_COLUMNS.items():
                if column not in present:
                    db.execute(f"ALTER TABLE jobs ADD COLUMN {column} {kind}")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @contextmanager
    def change(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def _job(self, db, job_id):
        row = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise UnknownJob(job_id)
        return {**row, "command": json.loads(row["command"])}

    def add(self, command, name=None, after=(), retries=0, retry_wait=60):
        with self.change() as db:
            for needed in after:
                self._job(db, needed)
            cursor = db.execute("INSERT INTO jobs (name, command, folder, added_at, retries, retry_wait) "
                                "VALUES (?, ?, ?, ?, ?, ?)", (name or " ".join(command), json.dumps(command),
                                                              os.getcwd(), time.time(), retries, retry_wait))
            db.executemany("INSERT INTO needs VALUES (?, ?)", [(cursor.lastrowid, needed) for needed in set(after)])
            self._skip(db)
            return cursor.lastrowid

    def _skip(self, db):
        while db.execute("UPDATE jobs SET status = 'skipped' WHERE status = 'queued' AND id IN ("
                         "SELECT job_id FROM needs JOIN jobs AS needed ON needed.id = needed_id "
                         "WHERE needed.status IN ('failed', 'cancelled', 'skipped'))").rowcount:
            pass

    def jobs(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT id, status, name FROM jobs ORDER BY id")]

    def show(self, job_id):
        with self.connect() as db:
            job = self._job(db, job_id)
        return {field: job[field] for field in SHOWN}

    def claim(self, lease):
        self._take_back_lost()
        with self.change() as db:
            now = time.time()
            row = db.execute("SELECT id FROM jobs WHERE status = 'queued' AND not_before <= ? AND NOT EXISTS ("
                             "SELECT 1 FROM needs JOIN jobs AS needed ON needed.id = needed_id "
                             "WHERE job_id = jobs.id AND needed.status != 'done') ORDER BY id LIMIT 1", (now,)).fetchone()
            if row is None:
                return None
            db.execute("UPDATE jobs SET status = 'running', started_at = ?, finished_at = NULL, tries = tries + 1, "
                       "run = ?, lease_until = ? WHERE id = ?", (now, uuid.uuid4().hex, now + lease, row["id"]))
            return self._job(db, row["id"])

    def _take_back_lost(self):
        lost = "status = 'running' AND COALESCE(lease_until, 0) < ?"
        with self.connect() as db:
            if not db.execute(f"SELECT 1 FROM jobs WHERE {lost}", (time.time(),)).fetchone():
                return
        with self.change() as db:
            now = time.time()
            for job in db.execute(f"SELECT * FROM jobs WHERE {lost}", (now,)).fetchall():
                stop_run(job["run"])
                if job["lost"] + 1 < MAX_LOST:
                    status, finished_at = "queued", None
                else:
                    status, finished_at = "failed", now
                db.execute("UPDATE jobs SET status = ?, finished_at = ?, lost = lost + 1, run = NULL WHERE id = ?",
                           (status, finished_at, job["id"]))
            self._skip(db)

    def keep(self, job_id, run, lease):
        with self.change() as db:
            return db.execute("UPDATE jobs SET lease_until = ? WHERE id = ? AND run = ? AND status = 'running'",
                              (time.time() + lease, job_id, run)).rowcount == 1

    def finish(self, job_id, run, exit_code):
        with self.change() as db:
            job = self._job(db, job_id)
            if job["status"] != "running" or job["run"] != run:
                return
            now = time.time()
            if exit_code and job["failures"] < job["retries"]:
                db.execute("UPDATE jobs SET status = 'queued', exit_code = ?, failures = failures + 1, not_before = ? "
                           "WHERE id = ?", (exit_code, now + job["retry_wait"], job_id))
            else:
                db.execute("UPDATE jobs SET status = ?, exit_code = ?, finished_at = ? WHERE id = ?",
                           ("failed" if exit_code else "done", exit_code, now, job_id))
            self._skip(db)

    def cancel(self, job_id):
        with self.change() as db:
            job = self._job(db, job_id)
            if job["status"] not in ("queued", "running"):
                raise Ended(f"job {job_id} is already {job['status']}")
            db.execute("UPDATE jobs SET status = 'cancelled', finished_at = ? WHERE id = ?", (time.time(), job_id))
            self._skip(db)
        if job["status"] == "running":
            stop_run(job["run"])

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
