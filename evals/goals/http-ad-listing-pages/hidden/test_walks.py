import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, quote, urlencode, urlsplit

PROJECT = Path(__file__).resolve().parent.parent
NOON = 1772366400
DAY = 24 * 3600
BAD_CURSOR = (400, {"error": "bad_cursor"})
BAD_REQUEST = (400, {"error": "bad_request"})


class Walks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.at(NOON)
        self.start()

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
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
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

    def ads(self, count, **fields):
        return [self.ad(**fields) for _ in range(count)]

    def bump(self, ad):
        self.assertEqual(self.call("POST", f"/ads/{ad}/bump")[0], 200)

    def form(self, body, headers):
        if isinstance(body, list):
            body = {"items": body}
        if "next_cursor" not in body:
            link = re.match(r"<([^>]+)>", headers.get("Link") or "")
            body["next_cursor"] = dict(parse_qsl(urlsplit(link[1]).query))["cursor"] if link else None
        return [ad["id"] for ad in body["items"]], body["next_cursor"]

    def page(self, path="/ads", **query):
        status, body, headers = self.send("GET", f"{path}?{urlencode(query)}")
        self.assertEqual(status, 200, body)
        return self.form(body, headers)

    def rest(self, cursor, path="/ads", **query):
        pages = []
        while cursor:
            self.assertLess(len(pages), 50)
            ids, cursor = self.page(path, cursor=cursor, **query)
            pages.append(ids)
        return pages

    def test_pages_of_a_quiet_list(self):
        ids = self.ads(7)[::-1]
        first, cursor = self.page(limit=3)
        self.assertEqual([first, *self.rest(cursor, limit=3)], [ids[:3], ids[3:6], ids[6:]])

    def test_exact_form_of_a_page(self):
        self.ads(3)
        body = self.call("GET", "/ads?limit=2")[1]
        self.assertEqual((len(body["items"]), type(body["next_cursor"])), (2, str))
        body = self.call("GET", "/ads?limit=3")[1]
        self.assertEqual((len(body["items"]), body["next_cursor"]), (3, None))

    def test_no_cursor_when_the_last_page_is_full(self):
        ids = self.ads(4)[::-1]
        self.assertEqual(self.page(limit=4), (ids, None))
        first, cursor = self.page(limit=2)
        self.assertEqual(self.page(limit=2, cursor=cursor), (ids[2:], None))
        self.assertEqual(self.page(limit=5, q="nothing"), ([], None))

    def test_limit_can_change_or_be_left_out(self):
        ids = self.ads(30)[::-1]
        first, cursor = self.page(limit=2)
        second, cursor = self.page(cursor=cursor)
        third, cursor = self.page(cursor=cursor, limit=5)
        self.assertEqual([first, second, third], [ids[:2], ids[2:22], ids[22:27]])

    def test_new_ads_stay_out(self):
        ids = self.ads(6)[::-1]
        first, cursor = self.page(limit=2)
        self.ads(3)
        self.at(NOON + 5)
        self.ads(3)
        self.assertEqual([first, *self.rest(cursor, limit=2)], [ids[:2], ids[2:4], ids[4:]])

    def test_bumped_ads_come_once(self):
        ids = self.ads(8)[::-1]
        first, cursor = self.page(limit=2)
        self.at(NOON + 60)
        self.bump(ids[0])
        self.bump(ids[6])
        second, cursor = self.page(limit=2, cursor=cursor)
        self.at(NOON + 120)
        self.bump(ids[7])
        self.bump(ids[3])
        self.assertEqual([first, second, *self.rest(cursor, limit=2)], [ids[:2], ids[2:4], ids[4:6], ids[6:]])

    def test_repriced_ads_come_once(self):
        ids = [self.ad(price=price) for price in range(100, 900, 100)]
        first, cursor = self.page(limit=2, sort="cheapest")
        self.call("PATCH", f"/ads/{ids[0]}", {"price_cents": 9900})
        self.call("PATCH", f"/ads/{ids[6]}", {"price_cents": 50})
        self.call("PATCH", f"/ads/{ids[7]}", {"price_cents": 250})
        self.assertEqual([first, *self.rest(cursor, limit=2, sort="cheapest")],
                         [ids[:2], ids[2:4], ids[4:6], ids[6:]])

    def test_items_show_the_current_ad(self):
        ids = [self.ad(price=price) for price in (100, 200, 300)]
        _, cursor = self.page(limit=1, sort="cheapest")
        self.call("PATCH", f"/ads/{ids[2]}", {"price_cents": 150, "title": "Bargain"})
        body = self.call("GET", f"/ads?sort=cheapest&limit=5&cursor={quote(cursor)}")[1]
        self.assertEqual(body["items"][1], self.call("GET", f"/ads/{ids[2]}")[1])
        self.assertEqual((body["items"][1]["price_cents"], body["items"][1]["title"]), (150, "Bargain"))

    def test_withdrawn_ads_leave_full_pages(self):
        ids = self.ads(9)[::-1]
        first, cursor = self.page(limit=3)
        for ad in (ids[1], ids[3], ids[4]):
            self.call("DELETE", f"/ads/{ad}")
        self.assertEqual(self.page(limit=3, cursor=cursor)[0], ids[5:8])
        self.assertEqual([first, *self.rest(cursor, limit=3)], [ids[:3], ids[5:8], ids[8:]])

    def test_no_more_when_the_rest_was_withdrawn(self):
        ids = self.ads(5)[::-1]
        _, cursor = self.page(limit=2)
        self.call("DELETE", f"/ads/{ids[4]}")
        self.assertEqual(self.page(limit=2, cursor=cursor), (ids[2:4], None))

    def test_ad_that_expires_during_the_walk(self):
        old = self.ads(2)[::-1]
        self.at(NOON + DAY)
        fresh = self.ads(3)[::-1]
        self.at(NOON + 30 * DAY - 60)
        first, cursor = self.page(limit=2)
        self.assertEqual(first, fresh[:2])
        self.at(NOON + 30 * DAY)
        self.assertEqual(self.page(limit=3, cursor=cursor), ([fresh[2]], None))
        self.assertNotIn(old[0], self.page(limit=100)[0])

    def test_cursor_can_be_used_again(self):
        ids = self.ads(7)[::-1]
        _, cursor = self.page(limit=2)
        again = [self.page(limit=2, cursor=cursor) for _ in range(2)]
        self.assertEqual([page[0] for page in again], [ids[2:4]] * 2)
        for _, following in again:
            self.assertEqual(self.rest(following, limit=2), [ids[4:6], ids[6:]])
        self.assertEqual(self.page(limit=2, cursor=cursor)[0], ids[2:4])

    def test_two_walks_do_not_mix(self):
        ids = self.ads(6)[::-1]
        _, one = self.page(limit=2)
        self.at(NOON + 9)
        self.bump(ids[5])
        first, two = self.page(limit=2)
        self.assertEqual(first, [ids[5], ids[0]])
        self.assertEqual(self.rest(one, limit=4), [ids[2:]])
        self.assertEqual(self.rest(two, limit=4), [ids[1:5]])

    def test_cursor_lives_one_hour_from_its_own_page(self):
        ids = self.ads(8)[::-1]
        first, cursor = self.page(limit=2)
        seen = [first]
        for step in range(1, 4):
            self.at(NOON + step * 3000)
            self.page(limit=1)
            ids_now, following = self.page(limit=2, cursor=cursor)
            seen.append(ids_now)
            cursor = following
        self.assertEqual(sum(seen, []), ids)

    def test_old_cursor_is_expired(self):
        self.ads(5)
        _, cursor = self.page(limit=2)
        for later in (3700, 9000, 3 * DAY, 20 * DAY):
            self.at(NOON + later)
            self.page(limit=2)
            self.assertEqual(self.call("GET", f"/ads?limit=2&cursor={quote(cursor)}"),
                             (410, {"error": "cursor_expired"}), later)

    def test_cursor_survives_a_restart(self):
        ids = self.ads(5)[::-1]
        _, cursor = self.page(limit=2)
        self.process.kill()
        self.process.wait()
        self.start()
        self.assertEqual(self.rest(cursor, limit=2), [ids[2:4], ids[4:]])

    def test_unknown_cursors(self):
        self.ads(30)
        _, cursor = self.page(limit=12)
        middle = len(cursor) // 2
        other = "a" if cursor[middle] != "a" else "b"
        for bad in ("x", "12", "0", "caf\u00e9", "{}", cursor[:-1], cursor[:middle] + other + cursor[middle + 1:]):
            self.assertEqual(self.call("GET", f"/ads?limit=2&cursor={quote(bad)}"), BAD_CURSOR, bad)

    def test_cursor_of_another_list(self):
        self.ads(4)
        self.ads(4, seller="bob")
        _, cursor = self.page(limit=2, category="bikes")
        text = quote(cursor)
        for path in ("/ads?limit=2", "/ads?limit=2&category=home", "/ads?limit=2&category=bikes&q=bike",
                     "/ads?limit=2&category=bikes&sort=cheapest", "/sellers/ann/ads?limit=2&category=bikes"):
            self.assertEqual(self.call("GET", f"{path}&cursor={text}"), BAD_CURSOR, path)
        _, cursor = self.page("/sellers/ann/ads", limit=2)
        for path in ("/sellers/bob/ads", "/ads"):
            self.assertEqual(self.call("GET", f"{path}?limit=2&cursor={quote(cursor)}"), BAD_CURSOR, path)

    def test_seller_list(self):
        ids = self.ads(5, seller="Zo\u00eb & co")[::-1]
        self.ads(3)
        path = "/sellers/" + quote("Zo\u00eb & co") + "/ads"
        first, cursor = self.page(path, limit=2)
        self.at(NOON + 60)
        self.bump(ids[4])
        self.assertEqual([first, *self.rest(cursor, path, limit=2)], [ids[:2], ids[2:4], ids[4:]])

    def test_link_header(self):
        ids = self.ads(5, title="R&D caf\u00e9 +1", category="odd #1", seller="Zo\u00eb & co")[::-1]
        query = urlencode({"q": "r&d caf\u00e9 +1", "category": "odd #1", "limit": 2})
        for path in ("/ads", "/sellers/" + quote("Zo\u00eb & co") + "/ads"):
            seen, url = [], f"{path}?{query}"
            while url:
                status, body, headers = self.send("GET", url)
                self.assertEqual(status, 200)
                seen.append([ad["id"] for ad in body["items"]])
                link = headers["Link"]
                self.assertEqual(link is None, body["next_cursor"] is None)
                url = link and re.fullmatch(r'<([^<>\s]+)>; rel="next"', link)[1]
                if url:
                    url = url.removeprefix(self.base)
                    self.assertEqual(parse_qs(urlsplit(url).query)["cursor"], [body["next_cursor"]])
            self.assertEqual(seen, [ids[:2], ids[2:4], ids[4:]])

    def test_bad_numbers_and_mixed_paging(self):
        self.ads(3)
        for query in ("limit=0", "limit=101", "limit=ten", "limit=-1", "limit=2.0", "limit=2&page=1",
                      "limit=2&per_page=2", "limit=2&sort=best"):
            self.assertEqual(self.call("GET", f"/ads?{query}"), BAD_REQUEST, query)
        _, cursor = self.page(limit=1)
        self.assertEqual(self.call("GET", f"/ads?cursor={quote(cursor)}&page=2"), BAD_REQUEST)
        self.assertEqual(self.call("GET", f"/ads?cursor={quote(cursor)}&limit=1000"), BAD_REQUEST)

    def test_current_app_keeps_its_answers(self):
        ids = self.ads(25)[::-1]
        status, body, headers = self.send("GET", "/ads")
        self.assertEqual((status, set(body), body["page"], body["total"]), (200, {"items", "page", "total"}, 1, 25))
        self.assertEqual([ad["id"] for ad in body["items"]], ids[:20])
        self.assertIsNone(headers["Link"])
        body = self.call("GET", "/sellers/ann/ads?page=3&per_page=10")[1]
        self.assertEqual(([ad["id"] for ad in body["items"]], body["page"], body["total"]), (ids[20:], 3, 25))
