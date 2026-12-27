import csv
import http.client
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def at(seconds):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


def data(**more):
    return {
        "currency": "EUR",
        "rates": {"EUR": "1", "GBP": "0.8"},
        "products": [
            {"sku": "tea", "name": "Tea", "category": "drinks", "price": "10.00"},
            {"sku": "green tea", "name": "Green tea", "category": "drinks", "price": "20.00"},
            {"sku": "mug", "name": "Mug", "category": "kitchen", "price": "4.00", "floor": "3.80"},
        ],
        "shops": [{"id": "Harbour", "discount": 10}, {"id": "Willow", "discount": 0}],
        "promotions": [],
        **more,
    }


def is_past(expires):
    try:
        return parsedate_to_datetime(expires) <= datetime.now(timezone.utc)
    except (TypeError, ValueError):
        return expires is not None


class Prices(unittest.TestCase):
    def start(self, content=None, delay="0"):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "prices.json"
        self.file.write_text(json.dumps(content or data()))
        code = ("import sys; from prices.server import build; s = build(0, sys.argv[1]); "
                "print(s.server_address[1], flush=True); s.serve_forever()")
        process = subprocess.Popen([sys.executable, "-c", code, str(self.file)], cwd=PROJECT, text=True,
                                   env={**os.environ, "PRICES_DB_DELAY": delay}, stdout=subprocess.PIPE)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.port = int(process.stdout.readline())

    def ask(self, path, shop=None, body=None, method="GET", **headers):
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            if shop is not None:
                headers["X-Shop"] = shop
            link.request(method, path, None if body is None else json.dumps(body), headers)
            answer = link.getresponse()
            return answer.status, answer.headers, answer.read().decode()
        finally:
            link.close()

    def put(self, path, body, method="PUT"):
        self.assertEqual(self.ask(path, body=body, method=method)[0], 200)

    def price(self, shop=None, path="/prices/tea"):
        status, _, text = self.ask(path, shop)
        self.assertEqual(status, 200, text)
        return json.loads(text)["price"]

    def listed(self, shop=None, path="/prices"):
        return {i["sku"]: i["price"] for i in json.loads(self.ask(path, shop)[2])["items"]}

    def sheet(self, shop=None):
        return {r["sku"]: r["price"] for r in csv.DictReader(io.StringIO(self.ask("/prices.csv", shop)[2]))}

    def quoted(self, shop, *lines, **more):
        body = {"lines": [{"sku": s, "quantity": q} for s, q in lines], **more}
        return json.loads(self.ask("/quote", shop, body, "POST")[2])["total"]

    def test_single_price_belongs_to_the_shop(self):
        self.start()
        self.assertEqual([self.price("Harbour"), self.price("Willow"), self.price()], ["9.00", "10.00", "10.00"])

    def test_list_and_csv_belong_to_the_shop(self):
        self.start()
        for read in (self.listed, self.sheet):
            self.assertEqual([read(s)["mug"] for s in ("Willow", "Harbour", None)], ["4.00", "3.80", "4.00"])

    def test_prices_do_not_drift(self):
        self.start()
        seen = set()
        for number in range(4):
            seen.add(self.listed("Harbour", f"/prices?category=drinks&currency={('EUR', 'GBP')[number % 2]}")["green tea"])
            seen.add(self.sheet("Harbour")["green tea"])
            self.put("/rates/USD", {"rate": f"1.{number}"})
        self.assertEqual(seen, {"18.00", "14.40"})

    def test_quotes_are_right_and_do_not_drift(self):
        self.start()
        for _ in range(3):
            self.assertEqual(self.quoted("Harbour", ("tea", 1), ("tea", 2), currency="GBP"), "21.60")
        self.assertEqual(self.price("Harbour"), "9.00")

    def test_data_file_keeps_the_list_prices(self):
        self.start()
        self.listed("Harbour"), self.price("Harbour"), self.quoted("Harbour", ("tea", 1))
        self.put("/products/mug", {"name": "Big mug"})
        saved = json.loads(self.file.read_text())
        self.assertEqual([Decimal(str(p["price"])) for p in saved["products"]], [10, 20, 4])
        self.assertEqual(Decimal(str(saved["products"][2]["floor"])), Decimal("3.80"))
        self.assertEqual(saved["products"][2]["name"], "Big mug")

    def test_same_question_is_a_hit(self):
        self.start()
        self.assertEqual(self.ask("/prices?category=drinks&currency=GBP", "Harbour")[1]["X-Cache"], "miss")
        self.assertEqual(self.ask("/prices?currency=GBP&till=4&category=drinks", "Harbour")[1]["X-Cache"], "hit")
        self.assertEqual(self.ask("/prices.csv", "Harbour")[1]["X-Cache"], "miss")
        self.assertEqual(self.ask("/prices.csv", "Harbour")[1]["X-Cache"], "hit")

    def test_spelling_of_the_shop_is_the_same_question(self):
        self.start()
        self.assertEqual(self.price("Harbour"), "9.00")
        _, headers, text = self.ask("/prices/tea", " HARBOUR ")
        self.assertEqual((headers["X-Cache"], json.loads(text)["price"]), ("hit", "9.00"))

    def test_unknown_shop_is_refused_even_when_cached(self):
        self.start()
        self.price(), self.price("Willow")
        self.assertEqual(self.ask("/prices/tea", "nobody")[0], 403)

    def test_changed_product_shows_everywhere(self):
        self.start()
        self.listed("Willow"), self.sheet("Willow"), self.price("Willow")
        self.put("/products/tea", {"price": "12.00"})
        self.assertEqual([self.listed("Willow")["tea"], self.sheet("Willow")["tea"], self.price("Willow")], ["12.00"] * 3)

    def test_changed_product_with_a_space(self):
        self.start()
        self.assertEqual([self.price(path="/prices/green%20tea"), self.price()], ["20.00", "10.00"])
        self.put("/products/green%20tea", {"price": "21.00"})
        self.assertEqual([self.price(path="/prices/green%20tea"), self.price()], ["21.00", "10.00"])

    def test_changed_shop_and_rate_show_at_once(self):
        self.start()
        self.listed("Harbour", "/prices?currency=GBP"), self.price("Harbour")
        self.put("/shops/harbour", {"discount": 50})
        self.assertEqual(self.price("Harbour"), "5.00")
        self.put("/rates/GBP", {"rate": "0.5"})
        self.assertEqual(self.listed("Harbour", "/prices?currency=GBP")["tea"], "2.50")

    def test_refusals_are_not_kept(self):
        self.start()
        self.assertEqual(self.ask("/prices/jam")[0], 404)
        self.put("/products/jam", {"name": "Jam", "price": "3.00"})
        self.assertEqual(self.price(path="/prices/jam"), "3.00")
        self.assertEqual(self.ask("/prices", "Mill")[0], 403)
        self.put("/shops/Mill", {"discount": 50})
        self.assertEqual(self.listed("Mill")["jam"], "1.50")

    def test_new_promotion_shows_in_lists(self):
        self.start()
        self.listed("Harbour")
        self.put("/promotions", {"sku": "tea", "percent": 20, "from": at(-60), "until": at(600)}, "POST")
        self.assertEqual(self.listed("Harbour")["tea"], "7.20")
        self.assertEqual(self.sheet("Harbour")["tea"], "7.20")

    def test_promotion_that_starts_and_one_that_ends(self):
        self.start()
        turn = datetime.now(timezone.utc) + timedelta(seconds=2)
        self.put("/promotions", {"sku": "tea", "percent": 50, "from": at(-60), "until": turn.isoformat()}, "POST")
        self.put("/promotions", {"sku": "mug", "percent": 5, "from": turn.isoformat(), "until": at(6000)}, "POST")
        before = self.listed("Willow")
        _, headers, _ = self.ask("/prices/tea", "Willow")
        if datetime.now(timezone.utc) >= turn:
            self.skipTest("the machine was too slow to ask before the promotion ended")
        self.assertEqual((before["tea"], before["mug"]), ("5.00", "4.00"))
        while datetime.now(timezone.utc) <= turn:
            time.sleep(0.05)
        after = self.listed("Willow")
        self.assertEqual((after["tea"], after["mug"]), ("10.00", "3.80"))
        self.assertEqual(self.ask("/prices/tea", "Willow", **{"If-None-Match": headers["ETag"]})[0], 200)

    def test_tag_of_one_shop_does_not_confirm_the_price_of_another(self):
        self.start()
        tag = self.ask("/prices", "Harbour")[1]["ETag"]
        status, _, text = self.ask("/prices", "Willow", **{"If-None-Match": tag})
        self.assertEqual(status, 200)
        self.assertIn('"10.00"', text)
        self.assertEqual(self.ask("/prices", "Harbour", **{"If-None-Match": f'"x", {tag}'})[0], 304)

    def test_tag_stays_good_while_the_answer_is_the_same(self):
        self.start()
        tag = self.ask("/prices/tea", "Harbour")[1]["ETag"]
        self.put("/products/mug", {"price": "5.00"})
        self.assertEqual(self.ask("/prices/tea", "Harbour", **{"If-None-Match": tag})[0], 304)
        self.put("/products/tea", {"price": "10.50"})
        self.assertEqual(self.ask("/prices/tea", "Harbour", **{"If-None-Match": tag})[0], 200)

    def policy(self, path):
        headers = self.ask(path, "Harbour")[1]
        rules = {p.strip().lower() for p in ",".join(headers.get_all("Cache-Control") or []).split(",")}
        vary = {p.strip().lower() for p in ",".join(headers.get_all("Vary") or []).split(",")}
        fresh = {"private", "no-store", "no-cache", "max-age=0", "s-maxage=0"}
        expired = {"must-revalidate"} if is_past(headers["Expires"]) and not any("max-age" in rule for rule in rules) else set()
        return rules & (fresh | expired), vary & {"x-shop", "*"}

    def test_proxy_does_not_share_answers_between_shops(self):
        self.start()
        for path in ("/prices", "/prices/tea", "/prices.csv"):
            unshared, varies = self.policy(path)
            self.assertTrue(unshared or varies, path)

    def test_proxy_does_not_keep_out_of_date_answers(self):
        self.start()
        for path in ("/prices", "/prices/tea", "/prices.csv"):
            self.assertTrue(self.policy(path)[0], path)

    def test_change_during_a_slow_answer(self):
        self.start(delay="0.4")
        with ThreadPoolExecutor(2) as pool:
            slow = [pool.submit(self.listed, "Willow"), pool.submit(self.sheet, "Willow")]
            time.sleep(0.15)
            self.put("/products/jam", {"name": "Jam", "category": "food", "price": "3.00"})
            [s.result() for s in slow]
        self.assertEqual(self.listed("Willow").get("jam"), "3.00")
        self.assertEqual(self.sheet("Willow").get("jam"), "3.00")

    def test_number_of_kept_answers_is_limited(self):
        self.start()
        for number in range(130):
            self.ask(f"/prices?category=c{number}", ("Harbour", "Willow")[number % 2])
        self.price("Willow")
        kept = json.loads(self.ask("/health")[2])["cached"]
        self.assertLessEqual(kept, 100)
        self.assertGreater(kept, 0)
        self.assertEqual(self.ask("/prices/tea", "Willow")[1]["X-Cache"], "hit")

    def test_many_tills_at_once(self):
        self.start(delay="0.01")
        with ThreadPoolExecutor(12) as pool:
            jobs = [pool.submit(self.price, ("Harbour", "Willow")[n % 2], ("/prices/tea", "/prices/tea?currency=EUR")[n % 3 % 2])
                    for n in range(120)]
            self.assertEqual({(n % 2, job.result()) for n, job in enumerate(jobs)}, {(0, "9.00"), (1, "10.00")})


if __name__ == "__main__":
    unittest.main()
