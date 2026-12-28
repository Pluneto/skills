import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shop import fabrics, orders, rolls, website
from shop.database import connect
from shop.errors import Refused


class Shop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        patch = mock.patch.dict(os.environ, {"SHOP_TODAY": str(self.folder / "today")})
        patch.start()
        self.addCleanup(patch.stop)
        self.on("2026-12-03")
        self.db = connect(self.folder / "shop.db")
        self.addCleanup(self.db.close)
        fabrics.add(self.db, "linen", "Linen", "12.50")

    def on(self, day):
        (self.folder / "today").write_text(day)

    def order(self, *metres):
        return website.order(self.db, {"email": "ann@example.org", "lines": [{"fabric": "linen", "metres": length} for length in metres]})

    def refused(self, code, call, *args):
        with self.assertRaises(Refused) as caught:
            call(*args)
        self.assertEqual(caught.exception.code, code)

    def test_sell_from_the_shortest_roll(self):
        for metres in ("10", "4", "2"):
            rolls.receive(self.db, "linen", metres)
        self.assertEqual(orders.sell(self.db, "linen", "3"), "sold 3.00 m linen from roll 2, 37.50")
        self.assertEqual(rolls.stock(self.db)[1], "2  linen  1.00 m  free 1.00 m")
        self.refused("not_enough", orders.sell, self.db, "linen", "11")
        self.assertEqual(orders.day(self.db, "2026-12-03"), "2026-12-03  pieces 1  metres 3.00  paid 37.50")

    def test_reserve_and_pick_up(self):
        rolls.receive(self.db, "linen", "10")
        order = self.order(2.5)
        self.assertEqual(order, {"number": "2026-0001", "email": "ann@example.org", "state": "reserved", "until": "2026-12-17", "total": 31.25,
                                 "lines": [{"fabric": "linen", "metres": 2.5, "price": 31.25}]})
        self.assertEqual(rolls.stock(self.db), ["1  linen  10.00 m  free 7.50 m"])
        self.assertEqual(orders.open_orders(self.db), ["2026-0001  ann@example.org  until 2026-12-17  31.25"])
        self.assertEqual(orders.pickup(self.db, "2026-0001"), "picked up 2026-0001, 31.25")
        self.assertEqual(rolls.stock(self.db), ["1  linen  7.50 m  free 7.50 m"])
        self.refused("not_reserved", orders.pickup, self.db, "2026-0001")

    def test_cancel(self):
        rolls.receive(self.db, "linen", "10")
        self.order(4)
        orders.cancel(self.db, "2026-0001")
        self.assertEqual(website.fabrics(self.db), [{"code": "linen", "name": "Linen", "price": 12.5, "longest": 10.0}])

    def test_lengths(self):
        rolls.receive(self.db, "linen", "10")
        for metres in (0.2, 1.25, 0, -1):
            self.refused("bad_length", self.order, metres)
        self.refused("bad_request", self.order, None)

    def test_tidy(self):
        rolls.receive(self.db, "linen", "10")
        self.order(4)
        self.on("2026-12-17")
        self.assertEqual(orders.tidy(self.db), 0)
        self.on("2026-12-18")
        self.assertEqual(orders.tidy(self.db), 1)
        self.assertEqual(website.fabrics(self.db)[0]["longest"], 10)


if __name__ == "__main__":
    unittest.main()
