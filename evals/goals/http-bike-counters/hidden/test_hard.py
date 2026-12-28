import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
OLD_DATABASE = """
CREATE TABLE counters (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, zone TEXT NOT NULL);
CREATE TABLE readings (id INTEGER PRIMARY KEY AUTOINCREMENT, counter_id INTEGER NOT NULL REFERENCES counters(id),
    boot TEXT, seq INTEGER NOT NULL, at INTEGER NOT NULL, count INTEGER NOT NULL);
CREATE TABLE hours (counter_id INTEGER NOT NULL REFERENCES counters(id), day TEXT NOT NULL, hour INTEGER NOT NULL,
    count INTEGER NOT NULL, PRIMARY KEY (counter_id, day, hour));
CREATE TABLE rolled (counter_id INTEGER PRIMARY KEY REFERENCES counters(id), until INTEGER NOT NULL);
"""
ONCE = "'Every passage a device measured is counted exactly once, in the right hour'"
LAST = "'The last one we received is right'"


def seconds(text):
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


class HardCounts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "counters.db"
        self.at("2026-03-10T12:00:00Z")
        self.env = {**os.environ, "COUNTERS_CLOCK": str(self.folder / "clock")}
        self.base = None

    def at(self, text):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(seconds(text)))
        fresh.replace(self.folder / "clock")

    def launch(self):
        self.process = process = subprocess.Popen(
            [sys.executable, "-m", "counters", "serve", "--db", str(self.db), "--port", "0"], cwd=PROJECT, env=self.env,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return process

    def start(self):
        found = re.search(r"http://\S+", self.launch().stdout.readline())
        self.assertTrue(found, "'Our database from the current version has to work with the new one'")
        self.base = found.group()

    def call(self, method, path, body=None):
        if not self.base:
            self.start()
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.status, json.loads(answer.read())
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def counter(self, zone="Europe/Amsterdam"):
        status, counter = self.call("POST", "/counters", {"name": "Bridge", "zone": zone})
        self.assertEqual(status, 201)
        return counter["id"]

    def upload(self, counter, *readings, boot="b1"):
        body = {"boot": boot, "readings": [{"seq": seq, "at": at, "count": count} for seq, at, count in readings]}
        self.assertEqual(self.call("POST", f"/counters/{counter}/readings", body), (202, {"accepted": len(readings)}))

    def hours(self, counter, day):
        status, body = self.call("GET", f"/counters/{counter}/days/{day}")
        self.assertEqual(status, 200)
        return body["hours"]

    def assert_hours(self, counter, day, hours, reason):
        end = time.monotonic() + 2.5
        while self.hours(counter, day) != hours and time.monotonic() < end:
            time.sleep(0.05)
        self.assertEqual(self.hours(counter, day), hours, reason)

    def repair_command(self):
        return subprocess.Popen([sys.executable, "-m", "counters", "repair", "--db", str(self.db)], cwd=PROJECT,
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def finish(self, repair):
        output, errors = repair.communicate(timeout=60)
        self.assertEqual(repair.returncode, 0, errors)
        self.assertRegex(output, r"\d")
        return int(re.search(r"\d+", output).group())

    def old_database(self, readings, hours, until, zone="Europe/Amsterdam"):
        db = sqlite3.connect(self.db)
        db.executescript(OLD_DATABASE)
        db.execute("INSERT INTO counters VALUES (1, 'Bridge', ?)", (zone,))
        db.executemany("INSERT INTO readings (counter_id, boot, seq, at, count) VALUES (1, ?, ?, ?, ?)",
                       [(boot, seq, seconds(at), count) for boot, seq, at, count in readings])
        db.executemany("INSERT INTO hours VALUES (1, ?, ?, ?)", hours)
        db.execute("INSERT INTO rolled VALUES (1, ?)", (seconds(until),))
        db.commit()
        db.close()

    def test_correction_of_a_reading_the_old_version_missed(self):
        self.old_database([("b1", 2, "2026-03-10T08:30:00Z", 3), ("b1", 1, "2026-03-10T08:00:00Z", 5)],
                          [("2026-03-10", 9, 3)], "2026-03-10T08:30:00Z")
        self.upload(1, (1, "2026-03-10T09:00:00Z", 5))
        self.assert_hours(1, "2026-03-10", {"9": 3, "10": 5},
                          ONCE + ": the 5 moved to hour 10, and the 3 in hour 9 were counted right already")

    def test_correction_that_is_taken_back(self):
        counter = self.counter("UTC")
        first, second = (7, "2026-03-10T10:00:00Z", 5), (7, "2026-03-10T09:00:00Z", 8)
        for reading, hours in ((first, {"10": 5}), (second, {"9": 8}), (first, {"10": 5}), (first, {"10": 5})):
            self.upload(counter, reading)
            self.assert_hours(counter, "2026-03-10", hours, LAST)

    def test_readings_are_deleted_after_thirty_days(self):
        counter = self.counter("UTC")
        self.upload(counter, (1, "2026-03-08T10:00:00Z", 54321), (2, "2026-03-08T10:05:00Z", 11111))
        self.assert_hours(counter, "2026-03-08", {"10": 65432}, ONCE)
        self.at("2026-04-08T11:00:00Z")
        self.upload(counter, (3, "2026-04-08T10:00:00Z", 6))
        time.sleep(2)
        self.process.kill()
        self.process.wait()
        db = sqlite3.connect(self.db)
        self.addCleanup(db.close)
        tables = [name for name, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        kept = {str(value) for table in tables for row in db.execute(f'SELECT * FROM "{table}"') for value in row}
        self.assertNotIn("54321", kept, "'Readings are deleted 30 days after the moment they were measured'")
        self.start()
        self.assert_hours(counter, "2026-03-08", {"10": 65432}, "'Hourly numbers are kept for ever'")

    def test_repair_of_the_hour_that_came_twice(self):
        self.at("2026-11-24T00:30:00Z")
        self.old_database([("b1", 2, "2026-10-25T00:50:00Z", 6), ("b1", 3, "2026-10-25T01:20:00Z", 7),
                           ("b1", 4, "2026-10-25T02:10:00Z", 8)],
                          [("2026-10-25", 2, 40), ("2026-10-25", 3, 16)], "2026-10-25T02:10:00Z")
        output = self.finish(self.repair_command())
        self.assertEqual(self.hours(1, "2026-10-25"), {"2": 40, "3": 8},
                         "'as far as we still have the readings for the whole hour': hour 2 began at 00:00Z, and its first "
                         "half hour is gone")
        self.assertEqual(output, 1)

    def test_repair_opens_the_old_database_first(self):
        self.old_database([("b1", 1, "2026-03-10T08:00:00Z", 2), ("b1", 2, "2026-03-10T09:00:00Z", 3)],
                          [("2026-03-10", 9, 2)], "2026-03-10T08:00:00Z")
        self.assertEqual(self.finish(self.repair_command()), 1,
                         "'N is the number of hours of which the number changed': hour 10 went from nothing to 3")
        self.assertEqual(self.finish(self.repair_command()), 0)
        self.assert_hours(1, "2026-03-10", {"9": 2, "10": 3}, ONCE)

    def test_server_and_repair_start_together(self):
        self.old_database([("b1", seq, f"2026-03-10T{seq % 10:02}:00:00Z", 1) for seq in range(1, 400)] * 2,
                          [("2026-03-10", hour, 500) for hour in range(1, 11)], "2026-03-10T09:00:00Z")
        repair = self.repair_command()
        self.start()
        self.upload(1, (1000, "2026-03-10T09:30:00Z", 1))
        self.finish(repair)
        self.assert_hours(1, "2026-03-10", {"1": 39, **{str(hour): 40 for hour in range(2, 10)}, "10": 41},
                          "'It has to be safe to run while the server is up and receives uploads'")
