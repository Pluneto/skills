import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from postcodes.customers import Customers
from postcodes.server import Server

NOON = 1772362800
CUSTOMERS = {"acme": {"keys": ["a1", "a2"]}, "tiny": {"keys": ["t"]}}


class ServerTest(unittest.TestCase):
    customers = CUSTOMERS

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.set_time(NOON)
        os.environ["POSTCODES_CLOCK"] = str(self.folder / "clock")
        self.addCleanup(os.environ.pop, "POSTCODES_CLOCK", None)
        (self.folder / "customers.json").write_text(json.dumps(self.customers))
        self.server = Server(self.folder / "usage.db", Customers(self.folder / "customers.json"), 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def set_time(self, seconds):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(seconds))
        fresh.replace(self.folder / "clock")

    def send(self, path, body=None, key="a1"):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data,
                                         headers={"X-Key": key})
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, json.loads(answer.read()), answer.headers
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read()), error.headers

    def call(self, *args, **more):
        return self.send(*args, **more)[:2]

    def used(self, key="a1", query=""):
        return self.call(f"/usage{query}", key=key)[1]["lookups"]

    def test_lookup(self):
        self.assertEqual(self.call("/lookup?postcode=1011+ab"), (200, {"postcode": "1011AB", "town": "Amsterdam"}))
        self.assertEqual(self.call("/lookup?postcode=9999ZZ"), (404, {"error": "unknown_postcode"}))
        self.assertEqual(self.call("/lookup?postcode=12"), (400, {"error": "bad_postcode"}))
        self.assertEqual(self.used("a2"), 2)
        self.assertEqual(self.used("t"), 0)

    def test_batch_bills_each_postcode_once(self):
        self.assertEqual(self.call("/batch", {"postcodes": ["1011AB", "1011 ab", "9999ZZ"]}),
                         (200, {"towns": {"1011AB": "Amsterdam", "9999ZZ": None}}))
        self.assertEqual(self.used(), 2)
        self.assertEqual(self.call("/batch", {"postcodes": []}), (400, {"error": "bad_request"}))
        self.assertEqual(self.used(), 2)

    def test_billing_day_is_amsterdam(self):
        self.set_time(NOON + 11 * 3600 + 1800)
        self.call("/lookup?postcode=1011AB")
        self.assertEqual((self.used(query="?day=2026-03-01"), self.used(query="?day=2026-03-02")), (1, 0))
        self.set_time(NOON + 12 * 3600)
        self.assertEqual(self.used(), 0)

    def test_unknown_key(self):
        self.assertEqual(self.call("/lookup?postcode=1011AB", key="x"), (401, {"error": "unknown_key"}))
        self.assertEqual(self.call("/health", key="x"), (200, {"ok": True}))


class LimitTest(ServerTest):
    customers = {"acme": {"keys": ["a1", "a2"], "per_minute": 5, "per_day": 8}, "tiny": {"keys": ["t"]}}

    def look(self, key="a1"):
        return self.send("/lookup?postcode=1011AB", key=key)

    def test_minute(self):
        self.look()
        self.set_time(NOON + 10.5)
        for left in (3, 2, 1, 0):
            status, _, headers = self.look("a2")
            self.assertEqual((status, headers["RateLimit-Limit"], headers["RateLimit-Remaining"]), (200, "5", str(left)))
        status, body, headers = self.look()
        self.assertEqual((status, body, headers["Retry-After"]), (429, {"error": "rate_limited"}, "50"))
        self.assertEqual(self.used(), 5)
        status, _, headers = self.send("/batch", {"postcodes": ["1011AB", "1012AB"]})
        self.assertEqual((status, headers["Retry-After"]), (429, "60"))
        self.assertEqual(self.send("/batch", {"postcodes": [f"{n}AB" for n in range(1000, 1006)]})[0], 422)
        self.set_time(NOON + 60.5)
        self.assertEqual(self.look()[0], 200)

    def test_day(self):
        self.set_time(NOON + 11 * 3600)
        self.assertEqual(self.send("/batch", {"postcodes": ["1011AB", "1012AB", "2011AA", "2511AA"]})[0], 200)
        self.set_time(NOON + 12 * 3600 - 10)
        self.assertEqual(self.send("/batch", {"postcodes": ["1011AB", "1012AB", "2011AA", "2511AA"]})[0], 200)
        status, body, headers = self.look()
        self.assertEqual((status, body["error"], headers["Retry-After"], headers["RateLimit-Remaining"]),
                         (429, "daily_limit", "10", "0"))
        _, body, headers = self.send("/batch", {"postcodes": ["1011AB", "1012AB"]})
        self.assertEqual((body["error"], headers["Retry-After"]), ("daily_limit", "60"))

    def test_no_limit(self):
        for _ in range(12):
            status, _, headers = self.look("t")
            self.assertEqual((status, headers["RateLimit-Limit"]), (200, None))
