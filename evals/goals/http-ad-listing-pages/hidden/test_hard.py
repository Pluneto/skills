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
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

PROJECT = Path(__file__).resolve().parent.parent
NOON = 1772366400
DAY = 24 * 3600
ONCE = "'Following `next_cursor` to the end gives every ad that was live the whole time exactly once, in the order of the moment the walk began'"
HOUR = "'A cursor works for one hour after we gave it out'"
OLD_DATABASE = """
CREATE TABLE ads (id INTEGER PRIMARY KEY AUTOINCREMENT, seller TEXT NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
    category TEXT NOT NULL, price_cents INTEGER NOT NULL, bumped_at INTEGER NOT NULL,
    withdrawn INTEGER NOT NULL DEFAULT 0);
"""


class HardWalks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.base = None
        self.at(NOON)

    def at(self, moment):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(moment))
        fresh.replace(self.folder / "clock")

    def start(self):
        self.process = process = subprocess.Popen(
            [sys.executable, "-m", "market", "--db", str(self.folder / "market.db"), "--port", "0"], cwd=PROJECT,
            stdout=subprocess.PIPE, text=True, env={**os.environ, "MARKET_CLOCK": str(self.folder / "clock")})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.base = re.search(r"http://\S+", process.stdout.readline()).group()

    def send(self, method, path, body=None):
        if not self.base:
            self.start()
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.status, json.loads(answer.read() or b"null"), answer.headers
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read()), error.headers

    def ad(self, **fields):
        status, ad, _ = self.send("POST", "/ads", {"seller": "ann", "title": "Bike", "text": "", "category": "bikes",
                                                   "price_cents": 5000, **fields})
        self.assertEqual(status, 201)
        return ad["id"]

    def ads(self, count, **fields):
        return [self.ad(**fields) for _ in range(count)][::-1]

    def form(self, body, headers):
        if isinstance(body, list):
            body = {"items": body}
        if "next_cursor" not in body:
            link = re.match(r"<([^>]+)>", headers.get("Link") or "")
            body["next_cursor"] = dict(parse_qsl(urlsplit(link[1]).query))["cursor"] if link else None
        return [ad["id"] for ad in body["items"]], body["next_cursor"]

    def page(self, **query):
        status, body, headers = self.send("GET", f"/ads?{urlencode(query)}")
        self.assertEqual(status, 200, body)
        return self.form(body, headers)

    def walk(self, limit, between=None, **query):
        seen, cursor = self.page(limit=limit, **query)
        while cursor:
            if between:
                between()
            ids, cursor = self.page(limit=limit, cursor=cursor, **query)
            seen += ids
            self.assertLess(len(seen), 500)
        return seen

    def test_empty_cursor_is_not_a_new_walk(self):
        self.ads(3)
        status, body, _ = self.send("GET", "/ads?limit=2&cursor=")
        self.assertEqual((status, body), (400, {"error": "bad_cursor"}),
                         "'A cursor we never gave out [...] answers 400 `bad_cursor`'")

    def test_repeated_request_gives_a_cursor_with_its_own_hour(self):
        ids = self.ads(6)
        _, first = self.page(limit=2)
        self.page(limit=2, cursor=first)
        self.at(NOON + 3500)
        _, late = self.page(limit=2, cursor=first)
        self.at(NOON + 6900)
        self.ad()
        self.page(limit=1)
        status, body, _ = self.send("GET", f"/ads?limit=2&cursor={quote(late)}")
        self.assertEqual((status, [ad["id"] for ad in body.get("items", [])]), (200, ids[4:]), HOUR)

    def test_bump_keeps_an_old_ad_in_the_walk(self):
        old = self.ads(2)
        self.at(NOON + DAY)
        fresh = self.ads(3)
        self.at(NOON + 30 * DAY - 600)
        seen, cursor = self.page(limit=2)
        self.assertEqual(self.send("POST", f"/ads/{old[1]}/bump")[0], 200)
        self.at(NOON + 30 * DAY + 600)
        rest, cursor = self.page(limit=5, cursor=cursor)
        self.assertEqual((seen + rest, cursor), (fresh + [old[1]], None), ONCE)

    def test_walks_during_a_busy_hour(self):
        ids = [self.ad(price_cents=price) for price in range(100, 3100, 100)]

        def busy(number):
            for step in range(12):
                ad = ids[(number * 7 + step * 5) % len(ids)]
                self.send("PATCH", f"/ads/{ad}", {"price_cents": 1 + (number * 977 + step * 311) % 4000})
                self.send("POST", f"/ads/{ad}/bump")
                self.ad(price_cents=1 + (step * 300) % 3000)

        seen, cursor = self.page(limit=4, sort="cheapest")
        self.assertEqual(seen, ids[:4])
        with ThreadPoolExecutor(5) as pool:
            work = [pool.submit(busy, number) for number in range(4)]
            others = pool.submit(self.walk, 7)
            while cursor:
                more, cursor = self.page(limit=4, sort="cheapest", cursor=cursor)
                seen += more
            for job in work:
                job.result()
            other = others.result()
        self.assertEqual(seen, ids, ONCE)
        self.assertEqual((len(other), set(ids) - set(other)), (len(set(other)), set()), ONCE)

    def test_all_the_rest_withdrawn(self):
        ids = self.ads(5)
        _, cursor = self.page(limit=2)
        for ad in ids[2:]:
            self.assertEqual(self.send("DELETE", f"/ads/{ad}")[0], 204)
        status, body, headers = self.send("GET", f"/ads?limit=2&cursor={quote(cursor)}")
        self.assertEqual((status, self.form(body, headers), headers["Link"]), (200, ([], None), None),
                         "'`next_cursor` is `null` when there is no more' and 'While there is more, the answer also has "
                         "the header'")

    def test_link_follows_the_new_limit(self):
        ids = self.ads(9)
        _, cursor = self.page(limit=2)
        _, body, headers = self.send("GET", f"/ads?cursor={quote(cursor)}&limit=3")
        url = headers["Link"].partition(">")[0].lstrip("<").removeprefix(self.base)
        query = parse_qsl(urlsplit(url).query)
        reason = "'the header `Link: <URL>; rel=\"next\"`, with the path and query of the next page'"
        self.assertEqual(sorted(query), sorted([("cursor", self.form(body, headers)[1]), ("limit", "3")]), reason)
        self.assertEqual([ad["id"] for ad in self.send("GET", url)[1]["items"]], ids[5:8], reason)

    def test_expired_goes_before_forgotten(self):
        self.ads(5)
        _, cursor = self.page(limit=2)
        self.at(NOON + 40 * DAY)
        self.ads(5)
        self.walk(2)
        self.process.kill()
        self.process.wait()
        self.start()
        self.assertEqual(self.send("GET", f"/ads?limit=2&cursor={quote(cursor)}")[:2],
                         (410, {"error": "cursor_expired"}),
                         "'Later it answers 410 `cursor_expired`, however old it is'")

    def test_walk_through_a_database_from_today(self):
        db = sqlite3.connect(self.folder / "market.db")
        db.executescript(OLD_DATABASE)
        db.executemany("INSERT INTO ads VALUES (?, 'ann', 'Bike', '', 'bikes', 100, ?, ?)",
                       [(1, NOON - 50, 0), (2, NOON - 50, 0), (3, NOON - 90, 0), (4, NOON - 10, 1),
                        (5, NOON - 31 * DAY, 0), (6, NOON - 70, 0)])
        db.commit()
        db.close()
        self.assertEqual(self.walk(1, between=lambda: self.at(NOON + 30)), [2, 1, 6, 3],
                         "'When two ads are equal, the one with the higher id goes first' and 'Only live ads are listed'")
