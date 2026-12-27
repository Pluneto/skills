import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PROJECT = Path(__file__).resolve().parent.parent
SCHOOL = ZoneInfo("Europe/Amsterdam")
VERSION_1 = """
CREATE TABLE families (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, token TEXT NOT NULL UNIQUE);
CREATE TABLE children (id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL REFERENCES families(id),
    name TEXT NOT NULL, level INTEGER NOT NULL);
CREATE TABLE courses (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, level INTEGER NOT NULL,
    first_day TEXT NOT NULL, time TEXT NOT NULL, lessons INTEGER NOT NULL, places INTEGER NOT NULL,
    price_cents INTEGER NOT NULL);
CREATE TABLE enrolments (id INTEGER PRIMARY KEY AUTOINCREMENT, child_id INTEGER NOT NULL REFERENCES children(id),
    course_id INTEGER NOT NULL REFERENCES courses(id));
CREATE TABLE ledger (id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL REFERENCES families(id),
    at INTEGER NOT NULL, kind TEXT NOT NULL, cents INTEGER NOT NULL, text TEXT NOT NULL);
PRAGMA user_version = 1;
"""
VERSION_2 = VERSION_1 + """
ALTER TABLE enrolments ADD COLUMN status TEXT;
CREATE TABLE log (id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, who TEXT NOT NULL,
    action TEXT NOT NULL, subject TEXT NOT NULL);
PRAGMA user_version = 2;
"""


class SchoolCase(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "school.db"
        self.base = None
        self.at("2026-03-02 12:00")

    def at(self, text):
        moment = datetime.fromisoformat(text).replace(tzinfo=SCHOOL)
        fresh = self.folder / "clock.new"
        fresh.write_text(str(int(moment.timestamp())))
        fresh.replace(self.folder / "clock")

    def old_database(self, script, *rows):
        db = sqlite3.connect(self.db)
        db.executescript(script)
        for sql in rows:
            db.execute(sql)
        db.commit()
        db.close()

    def start(self):
        process = subprocess.Popen([sys.executable, "-m", "swimschool", "--db", str(self.db), "--office-token", "office",
                                    "--port", "0"], cwd=PROJECT, stdout=subprocess.PIPE, text=True,
                                   env={**os.environ, "SWIMSCHOOL_CLOCK": str(self.folder / "clock")})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.process = process
        self.base = re.search(r"http://\S+", process.stdout.readline()).group()

    def call(self, method, path, body=None, token="office"):
        if self.base is None:
            self.start()
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, method=method,
                                         headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.status, json.loads(answer.read() or b"null")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read() or b"null")

    def ok(self, *args, msg=None, **more):
        status, body = self.call(*args, **more)
        self.assertLess(status, 300, (args, body, msg))
        return body

    def refused(self, status, code, *args, msg=None, **more):
        self.assertEqual(self.call(*args, **more), (status, {"error": code}), msg)

    def family(self, *children, level=2):
        family = self.ok("POST", "/families", {"name": "Family of " + " ".join(children)})
        ids = [self.ok("POST", f"/families/{family['id']}/children", {"name": name, "level": level})["id"]
               for name in children]
        return family, *ids

    def children(self, *names):
        return [self.family(name)[1] for name in names]

    def course(self, **changes):
        return self.ok("POST", "/courses", {"name": "Frogs", "level": 2, "first_day": "2026-03-04", "time": "16:30",
                                            "lessons": 10, "places": 1, "price_cents": 10000, **changes})["id"]

    def enrol(self, child, course, **more):
        return self.ok("POST", "/enrolments", {"child": child, "course": course}, **more)["id"]

    def move(self, enrolment, course):
        return "POST", f"/enrolments/{enrolment}/move", {"course": course}

    def of_child(self, child):
        for family in range(1, 40):
            status, body = self.call("GET", f"/families/{family}/enrolments")
            if status == 404:
                break
            found = [row for row in body["enrolments"] if row["child"] == child]
            if found:
                return found
        return []

    def status(self, *children):
        states = [self.of_child(child)[-1]["status"] for child in children]
        return states[0] if len(states) == 1 else states

    def lines(self, family):
        return [(line["kind"], line["cents"]) for line in self.ok("GET", f"/families/{family['id']}/account")["lines"]]

    def free(self, course):
        return self.ok("GET", f"/courses/{course}")["free"]

    def cancel(self, course, day, reason="Pool closed"):
        return "POST", f"/courses/{course}/cancelled", {"date": day, "reason": reason}

    def log(self):
        return [(line["at"], line["who"], line["action"], line["subject"]) for line in self.ok("GET", "/log")["log"]]
