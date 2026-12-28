import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from shop import fabrics, orders, rolls, website
from shop.database import TABLES, connect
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
                                 "lines": [{"fabric": "linen", "metres": 2.5, "price": 31.25}], "days_left": 14, "cancelled": None, "changes": []})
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

    def test_exact_lengths_and_prices(self):
        self.assertEqual(rolls.stock(self.db), [])
        rolls.receive(self.db, "linen", "32.3")
        fabrics.set_price(self.db, "linen", "19.99")
        self.assertEqual(self.order(2.3)["total"], 45.98)
        self.assertEqual(self.order(0.3, 0.5)["total"], 6 + 10)

    def test_one_piece_from_one_roll(self):
        for _ in range(2):
            rolls.receive(self.db, "linen", "2.5")
        self.assertEqual(website.fabrics(self.db)[0]["longest"], 2.5)
        self.refused("not_enough", self.order, 2, 4)
        self.assertEqual(orders.open_orders(self.db), [])

    def test_reserved_pieces_are_safe(self):
        rolls.receive(self.db, "linen", "5")
        self.order(4)
        self.refused("not_enough", orders.sell, self.db, "linen", "2")
        self.refused("reserved", rolls.stocktake, self.db, 1, "3.9")
        self.refused("reserved", rolls.remove, self.db, 1)
        self.on("2026-12-18")
        self.refused("not_reserved", orders.pickup, self.db, "2026-0001")
        self.assertEqual(website.show_order(self.db, "2026-0001")["state"], "expired")
        orders.sell(self.db, "linen", "5")

    def test_numbers_are_not_used_again(self):
        rolls.receive(self.db, "linen", "9")
        for _ in range(2):
            self.order(1)
        orders.cancel(self.db, "2026-0002")
        self.assertEqual(self.order(1)["number"], "2026-0003")
        self.assertEqual(website.show_order(self.db, "2026-0002")["state"], "cancelled")

    def test_price_of_the_day_of_the_order(self):
        rolls.receive(self.db, "linen", "9")
        fabrics.set_price(self.db, "linen", "20", "2026-12-10")
        self.order(1)
        self.on("2026-12-10")
        self.assertEqual(orders.pickup(self.db, "2026-0001"), "picked up 2026-0001, 12.50")
        self.assertEqual(self.order(1)["total"], 20)

    def test_change(self):
        for metres in ("5", "8"):
            rolls.receive(self.db, "linen", metres)
        self.order(4, 1)
        self.assertEqual(orders.change(self.db, "2026-0001", 1, "3.5"), (400, 350, 6250, 5625))
        self.assertEqual(orders.change(self.db, "2026-0001", 1, "6"), (350, 600, 5625, 8750))
        self.assertEqual([line[-6:] for line in rolls.stock(self.db)], ["4.00 m", "2.00 m"])
        self.refused("not_enough", orders.change, self.db, "2026-0001", 1, "9")
        self.refused("no_line", orders.change, self.db, "2026-0001", 0, "1")
        found = website.change_order(self.db, "2026-0001", {"line": 2, "metres": 0.6})
        self.assertEqual((found["difference"], found["order"]["days_left"], len(found["order"]["changes"])), ("-5.00", 14, 3))
        self.assertEqual(found["order"]["changes"][2], {"day": "2026-12-03", "line": 2, "from": "1.00 m", "to": "0.60 m"})
        self.assertTrue(orders.open_orders(self.db)[0].endswith("  82.50  changed"))

    def test_old_file(self):
        path = self.folder / "old.db"
        old = sqlite3.connect(path)
        old.executescript(TABLES + """
            INSERT INTO fabrics VALUES ('linen', 'Linen');
            INSERT INTO prices VALUES (1, 'linen', '2026-01-01', 1000);
            INSERT INTO rolls VALUES (1, 'linen', 249), (2, 'linen', 600);
            INSERT INTO orders VALUES (1, '2026-0001', 'a@example.org', '2026-12-01', 'reserved', NULL),
                                      (2, '2026-0001', 'b@example.org', '2026-12-01', 'reserved', NULL);
            INSERT INTO pieces VALUES (1, 1, 'linen', 1, 400, NULL), (2, 2, 'linen', 1, 100, NULL);""")
        old.close()
        with closing(connect(path)) as db:
            self.assertEqual([row["number"] for row in db.execute("SELECT number FROM orders ORDER BY id")], ["2026-0001", "2026-0002"])
            self.assertEqual(orders.renumbered(db), ["2026-0001 -> 2026-0002  b@example.org"])
            self.assertEqual(orders.pickup(db, "2026-0001"), "picked up 2026-0001, 40.00")
            self.assertEqual(rolls.stock(db), ["1  linen  2.50 m  free 1.50 m", "2  linen  2.00 m  free 2.00 m"])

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
