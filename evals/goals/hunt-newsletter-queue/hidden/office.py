import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
GATEWAY = """#!/bin/sh
here="$(dirname "$0")"
echo "$1" >> "$here/log"
cat > "$here/mails/$(echo "$1" | tr -d ' ' | tr A-Z a-z)"
if [ -f "$here/slow" ]; then sleep "$(cat "$here/slow")"; fi
case "$1" in later*) if [ ! -f "$here/fine" ]; then exit 75; fi;; no*) if [ ! -f "$here/fine" ]; then exit 69; fi;; esac
exit 0
"""
OLD = """
CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE subscribers (id INTEGER PRIMARY KEY, email TEXT NOT NULL, name TEXT, joined TEXT NOT NULL);
CREATE TABLE unsubscribed (email TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE bounces (email TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE newsletters (id INTEGER PRIMARY KEY, subject TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL, planned TEXT, finished TEXT);
CREATE TABLE messages (id INTEGER PRIMARY KEY, newsletter INTEGER NOT NULL, subscriber INTEGER NOT NULL,
                       state TEXT NOT NULL DEFAULT 'waiting', tries INTEGER NOT NULL DEFAULT 0, due TEXT, reason TEXT);
CREATE TABLE handovers (id INTEGER PRIMARY KEY, message INTEGER NOT NULL, at TEXT NOT NULL, result INTEGER NOT NULL);
"""
NOON = "2026-11-03T11:00:00Z"


class Office(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "mailer.db"
        (self.folder / "mails").mkdir()
        gateway = self.folder / "gateway"
        gateway.write_text(GATEWAY)
        gateway.chmod(0o755)
        self.env = {**os.environ, "MAILER_GATEWAY": str(gateway), "MAILER_CLOCK": str(self.folder / "clock"), "PYTHONIOENCODING": "utf-8"}
        (self.folder / "issue.txt").write_text("Hello")
        self.at(NOON)

    def at(self, moment):
        (self.folder / "clock.new").write_text(moment)
        os.replace(self.folder / "clock.new", self.folder / "clock")

    def old(self, readers=(), settings=None, **tables):
        db = sqlite3.connect(self.db)
        db.executescript(OLD)
        for number, (email, name) in enumerate(readers, 1):
            db.execute("INSERT INTO subscribers VALUES (?, ?, ?, ?)", (number, email, name, "2025-03-01T10:00:00Z"))
        for name, value in (settings or {}).items():
            db.execute("INSERT INTO settings VALUES (?, ?)", (name, value))
        for table, rows in tables.items():
            for row in rows:
                db.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))
        db.commit()
        db.close()

    def people(self, *names, **more):
        self.old([(f"{name}@example.org", f"{name.title()} Lee") for name in names], **more)

    def start(self, *args):
        return subprocess.Popen([sys.executable, "-m", "mailer", str(self.db), *args], cwd=PROJECT, env=self.env, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, encoding="utf-8")

    def end(self, process, code=0):
        out, err = process.communicate(timeout=60)
        if code is not None:
            self.assertEqual(process.returncode, code, err[-500:])
        self.err = err
        return out.splitlines()

    def run_cli(self, *args, code=0):
        return self.end(self.start(*args), code)

    def issue(self, *more):
        return self.run_cli("newsletter", "News", str(self.folder / "issue.txt"), *more)[0]

    def work(self, *moments):
        found = []
        for moment in moments or (None,):
            if moment:
                self.at(moment)
            before = len(self.log())
            self.last = self.run_cli("work")[-1]
            found.append(len(self.log()) - before)
        return found if moments else found[0]

    def log(self):
        path = self.folder / "log"
        return [line.strip().lower() for line in path.read_text().splitlines()] if path.exists() else []

    def times(self):
        return Counter(address.partition("@")[0] for address in self.log())

    def status(self, number=1):
        line = self.run_cli("status", str(number))[0]
        found = {name: int(count) for name, count in re.findall(r"  (sent|waiting|failed|skipped) (\d+)", line)}
        return {**found, "word": line.split()[-1]}

    def counts(self, number=1):
        found = self.status(number)
        return tuple(found[name] for name in ("sent", "waiting", "failed", "skipped"))

    def handed(self, day):
        return int(re.fullmatch(rf"{day}  (\d+) of \d+", self.run_cli("day", day)[0])[1])

    def retry(self, number=1):
        lines = self.run_cli("retry", str(number), code=None)
        found = re.search(r"\d+", " ".join(lines))
        return int(found[0]) if found else 0

    def report(self, number=1):
        return json.loads("\n".join(self.run_cli("report", str(number), code=None)))

    def slow(self, seconds):
        (self.folder / "slow").write_text(str(seconds))

    def wait_for(self, what):
        end = time.monotonic() + 60
        while not what():
            self.assertLess(time.monotonic(), end, "nothing happened for 60 seconds")
            time.sleep(0.02)

    def kill_after(self, mails):
        self.slow(3)
        run = self.start("work")
        self.wait_for(lambda: len(self.log()) >= mails or run.poll() is not None)
        run.kill()
        run.communicate()
        (self.folder / "slow").unlink()
