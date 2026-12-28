import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from prices.server import build

DATA = {
    "currency": "EUR",
    "rates": {"EUR": "1", "GBP": "0.8"},
    "products": [
        {"sku": "tea", "name": "Tea", "category": "drinks", "price": "10.00"},
        {"sku": "mug", "name": "Mug", "category": "kitchen", "price": "4.00", "floor": "3.80"},
    ],
    "shops": [{"id": "Harbour", "discount": 10}, {"id": "Willow", "discount": 0}],
}


class Prices(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "prices.json"
        self.file.write_text(json.dumps(DATA))
        with mock.patch.dict(os.environ, {"PRICES_DB_DELAY": "0"}):
            self.server = build(0, self.file)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, path, shop=None, body=None, method=None, headers=None):
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", method=method,
                                         data=None if body is None else json.dumps(body).encode(),
                                         headers={**(headers or {}), **({"X-Shop": shop} if shop else {})})
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, answer.headers, answer.read().decode()
        except urllib.error.HTTPError as answer:
            with answer:
                return answer.code, answer.headers, answer.read().decode()

    def test_shop_price(self):
        self.assertEqual(json.loads(self.ask("/prices/tea", "harbour ")[2])["price"], "9.00")

    def test_list_and_floor(self):
        items = json.loads(self.ask("/prices?currency=GBP", "Harbour")[2])["items"]
        self.assertEqual([i["price"] for i in items], ["7.20", "3.04"])

    def test_csv(self):
        self.assertEqual(self.ask("/prices.csv?category=kitchen")[2].splitlines(), ["sku,name,price", "mug,Mug,4.00"])

    def test_quote(self):
        answer = self.ask("/quote", "Harbour", {"currency": "GBP", "lines": [{"sku": "tea", "quantity": 3}]})
        self.assertEqual(json.loads(answer[2]), {"currency": "GBP", "total": "21.60"})

    def test_second_request_is_a_hit(self):
        self.assertEqual(self.ask("/prices?category=drinks&currency=GBP")[1]["X-Cache"], "miss")
        self.assertEqual(self.ask("/prices?currency=GBP&category=drinks&x=1")[1]["X-Cache"], "hit")

    def test_changed_product(self):
        self.ask("/prices/tea")
        self.assertEqual(self.ask("/products/tea", body={"price": "12.00"}, method="PUT")[0], 200)
        self.assertEqual(json.loads(self.ask("/prices/tea")[2])["price"], "12.00")

    def test_etag(self):
        tag = self.ask("/prices")[1]["ETag"]
        self.assertEqual(self.ask("/prices", headers={"If-None-Match": tag})[0], 304)

    def price(self, shop, path="/prices/tea"):
        return json.loads(self.ask(path, shop)[2])["price"]

    def test_each_shop_gets_its_own_price_every_time(self):
        for _ in range(3):
            self.assertEqual((self.price("Willow"), self.price("Harbour"), self.price(None)), ("10.00", "9.00", "10.00"))
        order = {"lines": [{"sku": "tea", "quantity": 1}] * 2}
        self.assertEqual(json.loads(self.ask("/quote", "Harbour", order)[2])["total"], "18.00")

    def test_asking_does_not_change_the_data(self):
        self.price("Harbour")
        self.ask("/products/mug", body={"name": "Big mug"}, method="PUT")
        self.assertEqual(json.loads(self.file.read_text())["products"][0]["price"], "10.00")

    def test_changes_show_in_every_answer(self):
        self.ask("/prices", "Harbour"), self.ask("/prices.csv", "Harbour")
        self.ask("/products/tea", body={"price": "20.00"}, method="PUT")
        self.ask("/shops/harbour", body={"discount": 50}, method="PUT")
        self.assertIn('"10.00"', self.ask("/prices", "Harbour")[2])
        self.assertIn("tea,Tea,10.00", self.ask("/prices.csv", "Harbour")[2])

    def test_tag_follows_the_content(self):
        tag = self.ask("/prices/tea", "Willow")[1]["ETag"]
        self.assertEqual(self.ask("/prices/tea", "Harbour", headers={"If-None-Match": tag})[0], 200)
        self.ask("/products/mug", body={"price": "5.00"}, method="PUT")
        self.assertEqual(self.ask("/prices/tea", "Willow", headers={"If-None-Match": tag})[0], 304)

    def test_shared_caches_keep_nothing(self):
        self.assertIn("private", self.ask("/prices")[1]["Cache-Control"])

    def test_unknown_shop_is_refused_when_the_answer_is_cached(self):
        self.ask("/prices")
        self.assertEqual(self.ask("/prices", "nobody")[0], 403)

    def test_refusals(self):
        self.assertEqual(self.ask("/prices", "nobody")[0], 403)
        self.assertEqual(self.ask("/prices/nothing")[0], 404)
        self.assertEqual(self.ask("/prices?currency=XXX")[0], 400)


if __name__ == "__main__":
    unittest.main()
