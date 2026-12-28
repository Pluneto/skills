import http.client
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DATA = {
    "currency": "EUR",
    "rates": {"EUR": "1", "GBP": "0.8"},
    "products": [{"sku": "tea", "name": "Tea", "category": "drinks", "price": "10.00"},
                 {"sku": "mug", "name": "Mug", "category": "kitchen", "price": "2.30"}],
    "shops": [{"id": "Harbour", "discount": 10}, {"id": "Willow", "discount": 0}],
    "promotions": [],
}


def is_past(expires):
    try:
        return parsedate_to_datetime(expires) <= datetime.now(timezone.utc)
    except (TypeError, ValueError):
        return expires is not None


class HardPrices(unittest.TestCase):
    def start(self, delay="0"):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "prices.json"
        self.file.write_text(json.dumps(DATA))
        code = ("import sys; from prices.server import build; s = build(0, sys.argv[1]); "
                "print(s.server_address[1], flush=True); s.serve_forever()")
        process = subprocess.Popen([sys.executable, "-c", code, str(self.file)], cwd=PROJECT, text=True, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, env={**os.environ, "PRICES_DB_DELAY": delay})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.port = int(process.stdout.readline())

    def ask(self, path, shop=None, body=None, method="GET"):
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            link.request(method, path, None if body is None else json.dumps(body), {"X-Shop": shop} if shop else {})
            answer = link.getresponse()
            return answer.status, answer.headers, answer.read().decode()
        except (http.client.HTTPException, ConnectionError) as problem:
            return 0, {}, f"no answer: {problem!r}"
        finally:
            link.close()

    def price(self, shop, sku="tea", more=""):
        status, _, text = self.ask(f"/prices/{sku}{more}", shop)
        return json.loads(text)["price"] if status == 200 else (status, text)

    def listed(self, shop):
        status, _, text = self.ask("/prices", shop)
        return {item["sku"]: item["price"] for item in json.loads(text)["items"]} if status == 200 else (status, text)

    def test_product_without_a_usable_price_does_not_stop_the_list(self):
        for sku, body in (("jam", {"name": "Jam"}), ("jam", {"name": "Jam", "price": "cheap"}), ("tea", {"price": "cheap"}),
                          ("tea", {"price": ""})):
            with self.subTest(sku=sku, body=body):
                self.start()
                self.ask(f"/products/{sku}", body=body, method="PUT")
                promise = ("'Every shop gets its own correct price, everywhere the service gives out prices' and 'The data file must "
                           "never get wrong prices written into it'")
                found = self.listed("Harbour")
                self.assertIsInstance(found, dict, f"{promise}: {found}")
                self.assertEqual((found["tea"], found["mug"]), ("9.00", "2.07"), promise)
                self.assertNotIn("cheap", self.file.read_text(), promise)

    def test_unusable_discount_rate_or_promotion_does_not_stop_the_list(self):
        times = {"from": "2020-01-01T00:00:00Z", "until": "2021-01-01T00:00:00Z"}
        for method, path, body in (("PUT", "/shops/harbour", {"discount": "a lot"}), ("PUT", "/rates/EUR", {"rate": "low"}),
                                   ("POST", "/promotions", {"sku": "tea", "percent": 5, **times, "from": "last year"}),
                                   ("POST", "/promotions", {"sku": "tea", "percent": 5, **times, "until": "2021-01-01T00:00:00"})):
            with self.subTest(path=path, body=body):
                self.start()
                self.ask(path, body=body, method=method)
                promise = "'Every shop gets its own correct price, everywhere the service gives out prices.'"
                found = self.listed("Harbour")
                if isinstance(found, dict):
                    self.assertEqual(found, {"tea": "9.00", "mug": "2.07"}, promise)
                else:
                    self.assertGreaterEqual(found[0], 400, f"{promise} A refusal is an answer, a broken connection is not: {found}")

    def test_numbers_that_are_not_text_are_rounded_half_up_too(self):
        promise = "'only at the very end rounded to two decimals, half up'"
        self.start()
        status = self.ask("/products/tea", body={"price": 8.35}, method="PUT")[0]
        self.assertEqual(self.price("Harbour"), "7.52" if status == 200 else "9.00", promise)
        status = self.ask("/rates/GBP", body={"rate": 0.85}, method="PUT")[0]
        self.assertEqual(self.price("Willow", "mug", "?currency=GBP"), "1.96" if status == 200 else "1.84", promise)

    def test_proxy_may_not_keep_that_a_product_is_missing(self):
        self.start()
        status, headers, _ = self.ask("/prices/jam", "Willow")
        self.assertEqual(status, 404)
        rules = {rule.strip().lower() for rule in ",".join(headers.get_all("Cache-Control") or []).split(",")}
        self.assertTrue(rules & {"no-store", "no-cache", "private", "max-age=0", "s-maxage=0"} or is_past(headers["Expires"]),
                        "'it keeps every answer that the standard HTTP headers allow it to keep and share', which includes a 404 "
                        "without a rule, and 'An answer is never out of date'")

    def test_spaces_around_a_shop_id_when_it_is_changed(self):
        self.start()
        self.assertEqual(self.ask("/shops/%20HARBOUR%20", body={"discount": 50}, method="PUT")[0], 200)
        promise = "'Capitals and spaces around the id do not matter' and 'changes or creates a shop'"
        self.assertEqual(self.price("Harbour"), "5.00", promise)
        self.assertEqual(len(json.loads(self.file.read_text())["shops"]), 2, promise)

    def test_promotion_ends_while_a_slow_answer_is_made(self):
        self.start(delay="0.5")
        end = datetime.now(timezone.utc) + timedelta(seconds=1)
        body = {"sku": "tea", "percent": 50, "from": (end - timedelta(hours=1)).isoformat(), "until": end.isoformat()}
        self.assertEqual(self.ask("/promotions", body=body, method="POST")[0], 200)
        time.sleep(max((end - datetime.now(timezone.utc)).total_seconds() - 0.25, 0))
        self.ask("/prices/tea", "Willow"), self.ask("/prices", "Willow")
        while datetime.now(timezone.utc) <= end:
            time.sleep(0.05)
        promise = "'the start or end of a promotion, show in the very next answer'"
        self.assertEqual(self.price("Willow"), "10.00", promise)
        self.assertEqual(self.listed("Willow"), {"tea": "10.00", "mug": "2.30"}, promise)


if __name__ == "__main__":
    unittest.main()
