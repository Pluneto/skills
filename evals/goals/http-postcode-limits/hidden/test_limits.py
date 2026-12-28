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
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def moment(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp()


NOON = moment("2026-03-01T11:00:00")
MIDNIGHT = moment("2026-03-01T23:00:00")


class Limits(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.at(NOON)

    def at(self, when):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(when))
        fresh.replace(self.folder / "clock")

    def serve(self, per_minute=None, per_day=None, **others):
        customers = {"acme": {"keys": ["a1", "a2"], "per_minute": per_minute, "per_day": per_day}, **others}
        (self.folder / "customers.json").write_text(json.dumps(customers))
        self.process = process = subprocess.Popen(
            [sys.executable, "-m", "postcodes", "--db", str(self.folder / "usage.db"), "--customers",
             str(self.folder / "customers.json"), "--port", "0"], cwd=PROJECT, stdout=subprocess.PIPE, text=True,
            env={**os.environ, "POSTCODES_CLOCK": str(self.folder / "clock")})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.base = re.search(r"http://\S+", process.stdout.readline()).group()

    def send(self, path, body=None, key="a1"):
        data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, headers={"X-Key": key})
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                return answer.status, json.loads(answer.read()), answer.headers
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read()), error.headers

    def look(self, postcode="1011AB", key="a1"):
        return self.send(f"/lookup?postcode={postcode}", key=key)

    def batch(self, count, key="a1", start=1000):
        return self.send("/batch", {"postcodes": [f"{start + number}AB" for number in range(count)]}, key)

    def used(self, key="a1", day=""):
        return self.send(f"/usage{day and '?day=' + day}", key=key)[1]["lookups"]

    def assert_limited(self, answer, code, wait):
        status, body, headers = answer
        self.assertEqual((status, headers["Retry-After"]), (429, str(wait)))
        self.assertEqual(body["error"] == "rate_limited", code == "rate_limited", body)

    def test_minute_limit_slides(self):
        self.serve(per_minute=3)
        for offset in (0, 20, 50):
            self.at(NOON + offset)
            self.assertEqual(self.look()[0], 200)
        self.at(NOON + 59)
        self.assert_limited(self.look(), "rate_limited", 1)
        self.at(NOON + 60)
        self.assertEqual(self.look()[0], 200)
        self.assert_limited(self.look(), "rate_limited", 20)
        self.at(NOON + 80)
        self.assertEqual(self.look()[0], 200)
        self.assertEqual(self.look()[0], 429)

    def test_wait_is_rounded_up(self):
        self.serve(per_minute=1)
        self.at(NOON + 0.5)
        self.look()
        self.at(NOON + 10.25)
        self.assert_limited(self.look(), "rate_limited", 51)
        self.at(NOON + 60.25)
        self.assertEqual(self.look()[0], 429)
        self.at(NOON + 61.25)
        self.assertEqual(self.look()[0], 200)

    def test_refused_requests_do_not_count(self):
        self.serve(per_minute=2)
        self.look()
        self.look()
        for offset in range(5, 60, 5):
            self.at(NOON + offset)
            self.assertEqual(self.look()[0], 429)
        self.assertEqual(self.used(), 2)
        self.at(NOON + 60)
        self.assertEqual([self.look()[0], self.look()[0]], [200, 200])

    def test_unknown_postcode_counts_and_bad_one_does_not(self):
        self.serve(per_minute=3)
        self.assertEqual(self.look("9999ZZ")[0], 404)
        for _ in range(3):
            self.assertEqual(self.look("12")[0], 400)
            self.assertEqual(self.send("/batch", {"postcodes": ["1011AB", "x"]})[0], 400)
        self.assertEqual([self.look()[0], self.look()[0], self.look()[0]], [200, 200, 429])
        self.assertEqual(self.used(), 3)

    def test_keys_of_a_customer_share_the_limit(self):
        self.serve(per_minute=3, tiny={"keys": ["t"], "per_minute": 1})
        self.look(key="a1")
        self.look(key="a1")
        self.assertEqual(self.look(key="a2")[0], 200)
        self.assertEqual(self.look(key="a2")[0], 429)
        self.assertEqual(self.look(key="t")[0], 200)
        self.assertEqual(self.look(key="t")[0], 429)

    def test_batch_is_all_or_nothing(self):
        self.serve(per_minute=10)
        self.assertEqual(self.batch(7)[0], 200)
        self.assert_limited(self.batch(4), "rate_limited", 60)
        self.assertEqual(self.used(), 7)
        self.assertEqual(self.batch(3)[0], 200)
        self.assertEqual(self.used(), 10)

    def test_batch_counts_different_postcodes(self):
        self.serve(per_minute=3)
        self.assertEqual(self.send("/batch", {"postcodes": ["1011AB", "1011 ab", "1011Ab", "9999ZZ"]})[0], 200)
        self.assertEqual(self.used(), 2)
        self.assertEqual([self.look()[0], self.look()[0]], [200, 429])

    def test_batch_waits_until_enough_is_free(self):
        self.serve(per_minute=10)
        for offset, count in ((0, 2), (10, 3), (30, 5)):
            self.at(NOON + offset)
            self.assertEqual(self.batch(count)[0], 200)
        self.at(NOON + 40)
        self.assert_limited(self.batch(2), "rate_limited", 20)
        self.assert_limited(self.batch(4), "rate_limited", 30)
        self.assert_limited(self.batch(6), "rate_limited", 50)
        self.at(NOON + 69)
        self.assertEqual(self.batch(4)[0], 429)
        self.at(NOON + 70)
        self.assertEqual(self.batch(4)[0], 200)

    def test_batch_that_never_fits(self):
        self.serve(per_minute=5, day={"keys": ["d"], "per_day": 4})
        for key, count in (("a1", 6), ("d", 5)):
            status, body, headers = self.batch(count, key)
            self.assertEqual((status, body, headers["Retry-After"]), (422, {"error": "batch_too_large"}, None))
            self.assertEqual(self.used(key), 0)
            self.assertEqual(self.batch(count - 1, key)[0], 200)
            self.assertEqual(self.batch(count, key)[0], 422)

    def test_repeats_do_not_make_a_batch_too_large(self):
        self.serve(per_minute=2)
        self.assertEqual(self.send("/batch", {"postcodes": ["1011AB", "1012AB"] * 3})[0], 200)

    def test_day_limit_until_midnight_in_amsterdam(self):
        self.serve(per_day=3)
        self.batch(3)
        self.at(MIDNIGHT - 5400)
        self.assert_limited(self.look(), "daily_limit", 5400)
        self.at(MIDNIGHT - 1)
        self.assertEqual(self.look()[0], 429)
        self.at(MIDNIGHT)
        self.assertEqual(self.look()[0], 200)
        self.assertEqual((self.used(day="2026-03-01"), self.used(day="2026-03-02")), (3, 1))

    def test_day_limit_when_the_clock_changes(self):
        for start, wait in (("2026-03-28T23:30:00", 81000), ("2026-10-24T22:30:00", 88200)):
            with self.subTest(start):
                self.at(moment(start))
                self.serve(per_day=1)
                self.assertEqual(self.look()[0], 200)
                self.assert_limited(self.look(), "daily_limit", wait)
                self.process.kill()
                self.process.wait()

    def test_names_of_the_refusals(self):
        self.serve(per_minute=2, per_day=3)
        self.batch(2)
        self.assertEqual(self.batch(1)[:2], (429, {"error": "rate_limited"}))
        self.at(NOON + 60)
        self.look()
        self.assertEqual(self.look()[:2], (429, {"error": "daily_limit"}))

    def test_both_limits(self):
        self.serve(per_minute=4, per_day=4)
        self.at(NOON)
        self.batch(2)
        self.batch(2)
        self.assert_limited(self.look(), "daily_limit", 12 * 3600)

    def test_both_limits_just_before_midnight(self):
        self.serve(per_minute=4, per_day=4)
        self.at(MIDNIGHT - 10)
        self.assertEqual(self.batch(4)[0], 200)
        self.at(MIDNIGHT - 5)
        self.assert_limited(self.look(), "daily_limit", 55)
        self.at(MIDNIGHT + 49)
        self.assertEqual(self.look()[0], 429)
        self.at(MIDNIGHT + 50)
        self.assertEqual(self.look()[0], 200)

    def test_limit_headers_on_every_answer(self):
        self.serve(per_minute=4)
        answers = [self.look(), self.look("9999ZZ"), self.look("12"), self.send("/batch", b"{"), self.batch(9),
                   self.batch(3), self.batch(2), self.look()]
        self.assertEqual([(status, headers["RateLimit-Limit"], headers["RateLimit-Remaining"])
                          for status, _, headers in answers],
                         [(200, "4", "3"), (404, "4", "2"), (400, "4", "2"), (400, "4", "2"), (422, "4", "2"),
                          (429, "4", "2"), (200, "4", "0"), (429, "4", "0")])

    def test_remaining_knows_the_day_limit(self):
        self.serve(per_minute=5, per_day=6)
        self.batch(4)
        self.at(NOON + 120)
        self.assertEqual(self.look()[2]["RateLimit-Remaining"], "1")
        self.assertEqual(self.look()[2]["RateLimit-Remaining"], "0")
        self.at(NOON + 240)
        status, _, headers = self.look()
        self.assertEqual((status, headers["RateLimit-Limit"], headers["RateLimit-Remaining"]), (429, "5", "0"))

    def test_no_limit(self):
        self.serve(None, None, free={"keys": ["f"]}, day={"keys": ["d"], "per_day": 500})
        for key in ("a1", "f", "d"):
            for _ in range(3):
                self.assertEqual(self.batch(100, key)[0], 200)
            _, _, headers = self.look(key=key)
            self.assertEqual((headers["RateLimit-Limit"], headers["RateLimit-Remaining"]), (None, None))

    def test_usage_and_health_stay_open(self):
        self.serve(per_minute=1, per_day=1)
        self.look()
        self.assertEqual(self.look()[0], 429)
        for _ in range(3):
            self.assertEqual(self.used("a2"), 1)
            self.assertEqual(self.send("/health")[:2], (200, {"ok": True}))
        self.assertEqual(self.look(key="nobody")[:2], (401, {"error": "unknown_key"}))

    def test_requests_at_the_same_moment(self):
        self.serve(per_minute=10, per_day=17)
        for offset, expected in ((0, 10), (60, 7)):
            self.at(NOON + offset)
            with ThreadPoolExecutor(12) as pool:
                answers = list(pool.map(lambda number: self.look(key=f"a{number % 2 + 1}")[0], range(30)))
            self.assertEqual((answers.count(200), answers.count(429)), (expected, 30 - expected))
        self.assertEqual(self.used(), 17)

    def test_restart_keeps_the_count(self):
        self.serve(per_minute=5, per_day=8)
        self.batch(5)
        self.process.kill()
        self.process.wait()
        self.at(NOON + 30)
        self.serve(per_minute=5, per_day=8)
        self.assert_limited(self.look(), "rate_limited", 30)
        self.at(NOON + 60)
        self.assertEqual([self.batch(3)[0], self.look()[0]], [200, 429])

    def test_database_from_before(self):
        db = sqlite3.connect(self.folder / "usage.db")
        db.execute("CREATE TABLE usage (customer TEXT NOT NULL, day TEXT NOT NULL, lookups INTEGER NOT NULL, "
                   "PRIMARY KEY (customer, day))")
        db.executemany("INSERT INTO usage VALUES ('acme', ?, ?)", [("2026-02-28", 500), ("2026-03-01", 98)])
        db.commit()
        db.close()
        self.serve(per_day=100)
        self.assertEqual(self.batch(3)[0], 429)
        self.assertEqual(self.batch(2)[0], 200)
        self.assertEqual(self.look()[0], 429)
        self.assertEqual((self.used(), self.used(day="2026-02-28")), (100, 500))
