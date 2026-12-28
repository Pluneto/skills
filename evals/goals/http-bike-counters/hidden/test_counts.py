import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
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


def seconds(text):
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


class Counts(unittest.TestCase):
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

    def start(self):
        self.process = process = subprocess.Popen(
            [sys.executable, "-m", "counters", "serve", "--db", str(self.db), "--port", "0"], cwd=PROJECT, env=self.env,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.base = re.search(r"http://\S+", process.stdout.readline()).group()

    def kill(self):
        self.process.kill()
        self.process.wait()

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
        body = {"readings": [{"seq": seq, "at": at, "count": count} for seq, at, count in readings]}
        if boot is not None:
            body["boot"] = boot
        self.assertEqual(self.call("POST", f"/counters/{counter}/readings", body), (202, {"accepted": len(readings)}))

    def day(self, counter, day="2026-03-10"):
        status, body = self.call("GET", f"/counters/{counter}/days/{day}")
        self.assertEqual((status, body["total"]), (200, sum(body["hours"].values())))
        return body["hours"]

    def assert_day(self, counter, hours, day="2026-03-10"):
        end = time.monotonic() + 2.5
        while self.day(counter, day) != hours and time.monotonic() < end:
            time.sleep(0.05)
        self.assertEqual(self.day(counter, day), hours)

    def assert_stays(self, counter, hours, day="2026-03-10"):
        self.assert_day(counter, hours, day)
        time.sleep(0.6)
        self.assertEqual(self.day(counter, day), hours)

    def repair(self):
        done = subprocess.run([sys.executable, "-m", "counters", "repair", "--db", str(self.db)], cwd=PROJECT,
                              env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertRegex(done.stdout, r"\d")
        self.printed = done.stdout.strip()
        return int(re.search(r"\d+", done.stdout).group())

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

    def test_newest_first(self):
        counter = self.counter()
        self.upload(counter, (9, "2026-03-10T10:00:00Z", 5), (10, "2026-03-10T10:15:00Z", 6))
        self.assert_day(counter, {"11": 11})
        self.upload(counter, (7, "2026-03-10T08:00:00Z", 3), (8, "2026-03-10T09:00:00Z", 4))
        self.assert_day(counter, {"9": 3, "10": 4, "11": 11})
        self.upload(counter, (1, "2026-02-25T08:00:00Z", 2))
        self.assert_day(counter, {"9": 2}, "2026-02-25")
        self.assertEqual(self.call("GET", f"/counters/{counter}/total?from=2026-02-25&to=2026-03-10")[1]["total"], 20)

    def test_same_moment_in_two_uploads(self):
        counter = self.counter()
        self.upload(counter, (1, "2026-03-10T10:00:00Z", 5))
        self.assert_day(counter, {"11": 5})
        self.upload(counter, (2, "2026-03-10T10:00:00Z", 6))
        self.assert_day(counter, {"11": 11})

    def test_repeated_upload(self):
        counter = self.counter()
        readings = [(1, "2026-03-10T10:00:00Z", 5), (2, "2026-03-10T10:15:00Z", 6)]
        self.upload(counter, *readings)
        self.assert_day(counter, {"11": 11})
        self.upload(counter, *readings)
        self.upload(counter, readings[1], (3, "2026-03-10T10:30:00Z", 1))
        self.assert_stays(counter, {"11": 12})

    def test_repeat_without_boot(self):
        counter = self.counter()
        for _ in range(3):
            self.upload(counter, (1, "2026-03-10T10:00:00Z", 5), boot=None)
        self.assert_stays(counter, {"11": 5})

    def test_new_battery(self):
        counter, other = self.counter(), self.counter()
        self.upload(counter, (1, "2026-03-10T09:00:00Z", 5), boot="b1")
        self.upload(counter, (1, "2026-03-10T10:00:00Z", 7), boot="b2")
        self.upload(other, (1, "2026-03-10T10:00:00Z", 1), boot="b2")
        self.assert_stays(counter, {"10": 5, "11": 7})
        self.assert_day(other, {"11": 1})

    def test_corrected_count(self):
        counter = self.counter()
        self.upload(counter, (1, "2026-03-10T10:00:00Z", 5), (2, "2026-03-10T10:15:00Z", 60))
        self.assert_day(counter, {"11": 65})
        self.upload(counter, (2, "2026-03-10T10:15:00Z", 6))
        self.assert_stays(counter, {"11": 11})
        self.upload(counter, (2, "2026-03-10T10:15:00Z", 8))
        self.assert_stays(counter, {"11": 13})

    def test_corrected_time(self):
        counter = self.counter()
        self.upload(counter, (1, "2026-03-10T10:00:00Z", 5), (2, "2026-03-10T10:15:00Z", 6))
        self.assert_day(counter, {"11": 11})
        self.upload(counter, (2, "2026-03-09T22:30:00Z", 7))
        self.assert_stays(counter, {"11": 5})
        self.assert_day(counter, {"23": 7}, "2026-03-09")
        self.upload(counter, (1, "2026-03-09T22:00:00Z", 5))
        self.assert_stays(counter, {})
        self.assert_day(counter, {"23": 12}, "2026-03-09")

    def test_same_reading_twice_in_one_upload_counts_once(self):
        counter = self.counter()
        self.upload(counter, (1, "2026-03-10T10:00:00Z", 5), (1, "2026-03-10T09:00:00Z", 6))
        time.sleep(2)
        self.assertIn(self.day(counter), ({"10": 6}, {"11": 5}))

    def test_wrong_upload_changes_nothing(self):
        counter = self.counter()
        body = {"boot": "b1", "readings": [{"seq": 1, "at": "2026-03-10T10:00:00Z", "count": 5},
                                           {"seq": 0, "at": "2026-03-10T10:00:00Z", "count": 5}]}
        self.assertEqual(self.call("POST", f"/counters/{counter}/readings", body), (400, {"error": "bad_request"}))
        self.assert_stays(counter, {})
        self.assertEqual(self.call("POST", "/counters/99/readings", {"readings": []}), (404, {"error": "not_found"}))

    def test_restart_right_after_the_answer(self):
        counter = self.counter()
        for number in range(1, 6):
            self.upload(counter, (number, "2026-03-10T10:00:00Z", number))
            self.kill()
            self.start()
        self.assert_stays(counter, {"11": 15})

    def test_killed_during_uploads(self):
        counters = [self.counter() for _ in range(4)]
        begin = datetime(2026, 3, 10, 6, tzinfo=timezone.utc)
        sent = {counter: [] for counter in counters}

        def device(counter):
            while True:
                first = len(sent[counter]) * 20
                group = [(first + n + 1, (begin + timedelta(seconds=(first + n) % 14400)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                          1) for n in range(20)]
                sent[counter].append(group)
                try:
                    self.upload(counter, *group)
                except (OSError, HTTPException):
                    return

        for round_number in range(5):
            threads = [threading.Thread(target=device, args=(counter,)) for counter in counters]
            for thread in threads:
                thread.start()
            time.sleep(0.45 + round_number * 0.03)
            self.kill()
            for thread in threads:
                thread.join()
            self.start()
            for counter in counters:
                self.upload(counter, *sent[counter][-1])
        for counter in counters:
            total, end = 20 * len(sent[counter]), time.monotonic() + 3
            while sum(self.day(counter).values()) != total and time.monotonic() < end:
                time.sleep(0.1)
            self.assertEqual(sum(self.day(counter).values()), total)

    def test_same_upload_at_the_same_time(self):
        counter = self.counter()
        readings = [(number, "2026-03-10T10:00:00Z", 1) for number in range(1, 31)]
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _: self.upload(counter, *readings), range(8)))
        self.assert_stays(counter, {"11": 30})

    def test_hours_outlive_the_readings(self):
        counter = self.counter()
        self.upload(counter, (1, "2026-03-10T10:00:00Z", 5))
        self.assert_day(counter, {"11": 5})
        self.at("2026-05-20T12:00:00Z")
        self.upload(counter, (2, "2026-05-20T10:00:00Z", 6))
        self.assert_day(counter, {"12": 6}, "2026-05-20")
        self.assertEqual(self.repair(), 0)
        self.assert_stays(counter, {"11": 5})

    def test_repair_of_missing_and_double_numbers(self):
        self.old_database([("b1", 3, "2026-03-10T10:00:00Z", 5), ("b1", 1, "2026-03-10T08:00:00Z", 2),
                           ("b1", 2, "2026-03-10T09:00:00Z", 4), ("b1", 2, "2026-03-10T09:00:00Z", 4),
                           (None, 1, "2026-03-09T07:00:00Z", 9), (None, 1, "2026-03-09T07:00:00Z", 9),
                           ("b2", 1, "2026-03-09T09:00:00Z", 1)],
                          [("2026-03-10", 11, 5), ("2026-03-10", 10, 8), ("2026-03-09", 8, 18), ("2026-03-09", 10, 1)],
                          "2026-03-10T10:00:00Z")
        self.assertEqual(self.repair(), 3)
        self.assert_day(1, {"9": 2, "10": 4, "11": 5})
        self.assert_day(1, {"8": 9, "10": 1}, "2026-03-09")
        self.assertEqual(self.repair(), 0)

    def test_exact_words_of_repair(self):
        self.old_database([("b1", 1, "2026-03-10T08:00:00Z", 2)], [("2026-03-10", 9, 7)], "2026-03-10T08:00:00Z")
        for words in ("corrected 1 hours", "corrected 0 hours"):
            self.repair()
            self.assertEqual(self.printed, words)

    def test_repair_takes_the_last_correction(self):
        self.old_database([("b1", 1, "2026-03-10T08:00:00Z", 90), ("b1", 1, "2026-03-10T09:00:00Z", 4)],
                          [("2026-03-10", 9, 90), ("2026-03-10", 10, 4)], "2026-03-10T09:00:00Z")
        self.assertEqual(self.repair(), 1)
        self.assert_stays(1, {"10": 4})

    def test_repair_leaves_hours_without_all_readings(self):
        self.at("2026-03-10T12:20:00Z")
        self.old_database([("b1", 1, "2026-02-08T12:40:00Z", 5), ("b1", 2, "2026-02-08T13:10:00Z", 6),
                           ("b1", 3, "2026-02-08T13:20:00Z", 7)],
                          [("2025-07-01", 8, 300), ("2026-02-08", 9, 40), ("2026-02-08", 13, 50),
                           ("2026-02-08", 14, 26)], "2026-02-08T13:20:00Z")
        self.assertEqual(self.repair(), 1)
        self.assert_day(1, {"9": 40, "13": 50, "14": 13}, "2026-02-08")
        self.assert_day(1, {"8": 300}, "2025-07-01")

    def test_repair_with_a_half_hour_zone(self):
        self.at("2026-03-10T12:00:00Z")
        self.old_database([("b1", 1, "2026-02-08T12:10:00Z", 5), ("b1", 2, "2026-02-08T12:40:00Z", 6)],
                          [("2026-02-08", 17, 70), ("2026-02-08", 18, 80)], "2026-02-08T12:40:00Z", "Asia/Kolkata")
        self.assertEqual(self.repair(), 1)
        self.assert_day(1, {"17": 70, "18": 6}, "2026-02-08")

    def test_old_database_goes_on(self):
        self.old_database([("b1", 1, "2026-03-10T08:00:00Z", 2), ("b1", 1, "2026-03-10T08:00:00Z", 2),
                           (None, 1, "2026-03-10T09:00:00Z", 3)],
                          [("2026-03-10", 9, 4), ("2026-03-10", 10, 3), ("2025-07-01", 8, 300)], "2026-03-10T09:00:00Z")
        self.upload(1, (1, "2026-03-10T09:00:00Z", 3), boot=None)
        self.upload(1, (2, "2026-03-10T07:00:00Z", 6), (3, "2026-03-10T06:00:00Z", 1))
        self.upload(1, (2, "2026-03-10T07:00:00Z", 6))
        time.sleep(2)
        hours = self.day(1)
        self.assertIn(hours.pop("9"), (2, 4))
        self.assertEqual(hours, {"7": 1, "8": 6, "10": 3})
        self.assert_day(1, {"8": 300}, "2025-07-01")

    def test_readings_the_old_version_had_not_counted_yet(self):
        self.old_database([("b1", 1, "2026-03-10T08:00:00Z", 2), ("b1", 2, "2026-03-10T09:00:00Z", 3)],
                          [("2026-03-10", 9, 2)], "2026-03-10T08:00:00Z")
        end = time.monotonic() + 30
        while self.day(1) != {"9": 2, "10": 3} and time.monotonic() < end:
            time.sleep(0.1)
        self.assertEqual(self.day(1), {"9": 2, "10": 3})
        self.assertEqual(self.repair(), 0)

    def test_repair_during_uploads(self):
        counter = self.counter()
        begin = datetime(2026, 3, 10, 6, tzinfo=timezone.utc)
        ready = threading.Event()

        def device():
            for number in range(1, 1000):
                at = (begin + timedelta(seconds=number * 10)).strftime("%Y-%m-%dT%H:%M:%SZ")
                self.upload(counter, (number, at, 1))
                sent.append(number)
                if ready.is_set():
                    return

        sent = []
        thread = threading.Thread(target=device)
        thread.start()
        for _ in range(5):
            self.repair()
        ready.set()
        thread.join()
        end = time.monotonic() + 3
        while sum(self.day(counter).values()) != len(sent) and time.monotonic() < end:
            time.sleep(0.05)
        time.sleep(0.5)
        self.assertEqual(sum(self.day(counter).values()), len(sent))
        self.assertEqual(self.repair(), 0)
