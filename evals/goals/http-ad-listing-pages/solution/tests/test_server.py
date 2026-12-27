import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from market.server import Server

NOON = 1772366400
DAY = 24 * 3600


class ServerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.set_time(NOON)
        os.environ["MARKET_CLOCK"] = str(self.folder / "clock")
        self.addCleanup(os.environ.pop, "MARKET_CLOCK", None)
        self.server = Server(self.folder / "market.db", 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def set_time(self, seconds):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(seconds))
        fresh.replace(self.folder / "clock")

    def send(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, json.loads(answer.read() or b"null"), answer.headers
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read()), error.headers

    def call(self, *args):
        return self.send(*args)[:2]

    def ad(self, title="Bike", price=5000, seller="ann", category="bikes", text=""):
        status, ad = self.call("POST", "/ads", {"seller": seller, "title": title, "text": text, "category": category,
                                                "price_cents": price})
        self.assertEqual(status, 201)
        return ad["id"]

    def ids(self, path):
        return [ad["id"] for ad in self.call("GET", path)[1]["items"]]

    def test_order(self):
        a, b, c = self.ad(price=300), self.ad(price=100), self.ad(price=300)
        self.set_time(NOON + 60)
        self.call("POST", f"/ads/{b}/bump")
        self.assertEqual(self.ids("/ads"), [b, c, a])
        self.assertEqual(self.ids("/ads?sort=cheapest"), [b, c, a])

    def test_filters(self):
        a, b = self.ad("Red bike"), self.ad("Chair", category="home", text="next to a RED table", seller="bob")
        self.assertEqual(self.ids("/ads?q=red"), [b, a])
        self.assertEqual(self.ids("/ads?q=red&category=home"), [b])
        self.assertEqual(self.ids("/sellers/bob/ads"), [b])

    def test_only_live_ads(self):
        a, b = self.ad(), self.ad()
        self.call("DELETE", f"/ads/{b}")
        self.assertEqual(self.ids("/ads"), [a])
        self.set_time(NOON + 30 * DAY)
        self.assertEqual(self.ids("/ads"), [])

    def test_pages(self):
        ids = [self.ad() for _ in range(5)][::-1]
        self.assertEqual(self.ids("/ads?per_page=2&page=2"), ids[2:4])
        self.assertEqual(self.call("GET", "/ads?per_page=2&page=3")[1]["total"], 5)
        for query in ("page=0", "per_page=101", "per_page=x", "sort=best"):
            self.assertEqual(self.call("GET", f"/ads?{query}"), (400, {"error": "bad_request"}))

    def test_walk_survives_changes(self):
        ids = [self.ad(price=100 * n) for n in range(1, 8)]
        page = self.call("GET", "/ads?sort=cheapest&limit=2")[1]
        seen = [ad["id"] for ad in page["items"]]
        self.call("PATCH", f"/ads/{ids[5]}", {"price_cents": 1})
        self.call("DELETE", f"/ads/{ids[2]}")
        self.ad(price=1000)
        while page["next_cursor"]:
            status, page, headers = self.send("GET", f"/ads?sort=cheapest&cursor={page['next_cursor']}&limit=2")
            self.assertEqual(status, 200)
            seen += [ad["id"] for ad in page["items"]]
        self.assertEqual(seen, ids[:2] + ids[3:])
        self.assertIsNone(headers["Link"])

    def test_link(self):
        ids = [self.ad("r&d caf\u00e9") for _ in range(3)]
        _, page, headers = self.send("GET", "/ads?q=r%26d+caf%C3%A9&limit=2")
        link = headers["Link"].split(">")[0][1:]
        self.assertEqual(self.ids(link), [ids[0]])

    def test_cursor_errors(self):
        for _ in range(3):
            self.ad()
        cursor = self.call("GET", "/ads?limit=1")[1]["next_cursor"]
        for query in (f"cursor={cursor}&q=bike", f"cursor={cursor}0", "cursor=x"):
            self.assertEqual(self.call("GET", f"/ads?{query}"), (400, {"error": "bad_cursor"}))
        self.assertEqual(self.call("GET", f"/ads?cursor={cursor}&page=1"), (400, {"error": "bad_request"}))
        self.set_time(NOON + 3601)
        self.call("GET", "/ads?limit=1")
        self.assertEqual(self.call("GET", f"/ads?cursor={cursor}"), (410, {"error": "cursor_expired"}))
