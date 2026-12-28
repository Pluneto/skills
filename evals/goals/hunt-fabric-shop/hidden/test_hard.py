import unittest

from till import Till


class Hard(Till):
    def test_roll_with_the_least_that_is_enough(self):
        self.shop(6, 4, 9)
        self.reserve(3)
        self.reserve(4)
        self.assertEqual({roll: free for roll, (_, free) in self.stock().items()}, {1: 2, 2: 1, 3: 9},
                         "'A piece comes from the roll with the least fabric free that is still enough for it.'")
        self.run_cli("sell", "linen", "1.5")
        self.assertEqual(self.stock(), {1: (4.5, 0.5), 2: (4, 1), 3: (9, 9)}, "'nobody else can have them: what is free on a roll is its length without the reserved pieces'")

    def test_measured_roll_with_reserved_pieces(self):
        self.shop(9)
        self.reserve(4)
        self.run_cli("stocktake", "1", "3.9", code=2)
        self.assertEqual(self.stock(), {1: (9, 5)}, "'A roll can't be made shorter than what is reserved on it'")
        self.run_cli("stocktake", "1", "4.60")
        self.assertEqual(self.stock(), {1: (4.6, 0.6)}, "'Everything we measure is in steps of 10 cm'")

    def test_removing_a_roll(self):
        self.shop(9, 3)
        number = self.reserve(4)
        self.run_cli("remove", "1", code=2)
        self.assertIn(1, self.stock(), "'a roll with reserved pieces can't be removed'")
        self.run_cli("cancel", number)
        self.run_cli("remove", "1")
        self.assertEqual(self.longest(), 3)

    def test_roll_with_only_old_reservations(self):
        self.shop(9, 5)
        self.reserve(5)
        self.on("2026-12-18")
        self.run_cli("stocktake", "2", "1")
        self.run_cli("remove", "2")
        self.assertEqual(self.stock(), {1: (9, 9)}, "'From the next day on it is worth nothing and its pieces are free again, whether `tidy` has run or not.'")

    def test_everything_about_a_reservation_that_is_over(self):
        self.shop(9)
        number = self.reserve(4)
        self.on("2026-12-18")
        why = "'From the next day on it is worth nothing [...], whether `tidy` has run or not.'"
        self.assertEqual(self.get(number)["state"], "expired", why)
        self.assertEqual(self.open(), {}, "'`open` prints the reservations that can be picked up'")
        self.run_cli("pickup", number, code=2)
        self.refused("change", number, "1", "2")
        self.assertEqual(self.call("DELETE", f"/orders/{number}")[0], 409, why)
        self.assertEqual(self.stock(), {1: (9, 9)}, why)

    def test_half_cents(self):
        self.shop(9, price="12.95")
        found = self.order(0.3, 0.3)[1]
        self.assertEqual(([line["price"] for line in found["lines"]], found["total"]), ([3.89, 3.89], 7.78),
                         "'The price of a piece is rounded to a cent, half a cent up. The total is the sum of the pieces.'")
        self.assertEqual((self.open()[found["number"]], self.amount("pickup", found["number"]), self.amount("sell", "linen", "0.3")), ("7.78", "7.78", "3.89"))
        self.assertTrue(self.run_cli("day", "2026-12-03")[0].endswith("  paid 11.67"), "'`day` prints what was paid on a day'")

    def test_prices_as_they_were_entered(self):
        self.shop(30, price="19.99")
        self.assertEqual(self.call("GET", "/fabrics")[1][0]["price"], 19.99, "'Prices [...] as numbers: `2.3`, `12.95`'")
        for price in ("8.20", "4.35", "1.10"):
            self.run_cli("price", "linen", price)
            self.assertEqual(self.amount("sell", "linen", "1"), price, "'If two were entered for the same day, the last one counts.'")

    def test_price_entered_for_an_earlier_day_than_the_last(self):
        self.shop(9)
        self.run_cli("price", "linen", "30", "--from", "2027-01-01")
        self.run_cli("price", "linen", "20", "--from", "2026-12-10")
        found = []
        for day in ("2026-12-09", "2026-12-10", "2027-01-01"):
            self.on(day)
            found.append(self.order(1)[1]["total"])
        self.assertEqual(found, [10, 20, 30], "'A new price holds from its day on, and until then the old one does.'")

    def test_changed_order_keeps_its_price_and_day(self):
        self.shop(9)
        self.on("2026-12-30")
        number = self.reserve(2, 1)
        self.run_cli("price", "linen", "20", "--from", "2027-01-01")
        self.on("2027-01-05")
        self.assertEqual(self.change(number, 2, 3), 50, "'The price for a metre, the last day and the other lines stay.'")
        self.assertEqual(self.get(number)["until"], "2027-01-13", "'The price for a metre, the last day and the other lines stay.'")
        self.assertEqual(self.amount("pickup", number), "50.00", "'People pay the price of the day on which they ordered'")

    def test_change_moves_to_another_roll(self):
        self.shop(5, 9)
        number = self.reserve(4)
        self.change(number, 1, 6)
        self.assertEqual(self.stock(), {1: (5, 5), 2: (9, 3)}, "'The piece gets the new length by the usual rule'")
        self.change(number, 1, 4.5)
        self.assertEqual(self.stock(), {1: (5, 0.5), 2: (9, 9)}, "'what was reserved for the old one counts as free'")

    def test_numbers_of_the_till_and_the_website(self):
        self.shop(50)
        first = self.reserve(1)
        self.run_cli("sell", "linen", "1")
        self.run_cli("cancel", first)
        self.run_cli("sell", "linen", "1")
        last = self.reserve(1)
        self.assertEqual(last, "2026-0004", "'Orders of the website and sales at the till get a number', 'never given to a second order'")
        self.on("2027-01-01")
        self.assertEqual(self.reserve(1), "2027-0001", "'a number that starts at 1 every year'")

    def test_several_old_orders_with_one_number(self):
        self.old((3000,), [("2025-0007", "2025-12-30", "sold", [(1, 100, 999)]), ("2025-0007", "2025-12-30", "sold", [(1, 200, 1998)]),
                           *(("2026-0001", "2026-12-01", "reserved", [(1, metres * 100)]) for metres in (1, 2, 3))])
        self.assertEqual(self.open(), {"2026-0001": "10.00", "2026-0002": "20.00", "2026-0003": "30.00"}, "'Where orders have the same number, the oldest one keeps it.'")
        self.assertEqual((self.get("2025-0007")["lines"][0]["metres"], self.get("2025-0008")["lines"][0]["metres"]), (1, 2), "'the number after the highest one of its year'")
        self.assertTrue(self.run_cli("day", "2025-12-30")[0].endswith("  paid 29.97"), "'What people have paid stays as it is.'")
        self.assertEqual(self.reserve(1), "2026-0004", "'a number is never given to a second order'")

    def test_old_piece_never_takes_what_others_reserved(self):
        self.old((250, 500), [("2026-0001", "2026-12-01", "reserved", [(2, 300)]), ("2026-0002", "2026-12-01", "reserved", [(1, 400)])])
        self.run_cli("pickup", "2026-0002", code=2)
        self.assertEqual({roll: length for roll, (length, _) in self.stock().items()}, {1: 2.5, 2: 5}, "'takes it from another roll where it is free'")
        self.run_cli("cancel", "2026-0001")
        self.assertEqual(self.amount("pickup", "2026-0002"), "40.00", "'If there is none, it refuses and the reservation stays.'")

    def test_pickup_is_all_or_nothing(self):
        self.old((500, 250), [("2026-0001", "2026-12-01", "reserved", [(1, 200), (2, 600)])])
        self.run_cli("pickup", "2026-0001", code=2)
        self.assertEqual([length for length, _ in self.stock().values()], [5, 2.5], "'A mistake [...] changes nothing.'")
        self.assertEqual(self.run_cli("day", "2026-12-03"), ["2026-12-03  pieces 0  metres 0.00  paid 0.00"])
        self.assertEqual(self.get("2026-0001")["state"], "reserved", "'it refuses and the reservation stays'")

    def test_till_and_website_at_the_same_moment(self):
        self.shop(4)
        self.serve()

        def sell():
            return self.run_cli("sell", "linen", "1", code=None)

        found = self.together(*[lambda: self.order(1), sell] * 6)
        orders = [answer[1]["number"] for answer in found if isinstance(answer, tuple) and answer[0] == 201]
        sold = [answer for answer in found if isinstance(answer, list) and answer]
        why = "'the website and the till are busy at the same moment, which they are, so that has to be safe as well'"
        self.assertEqual(len(orders) + len(sold), 4, why)
        for number in orders:
            self.assertEqual(self.amount("pickup", number), "10.00", why)
        self.assertEqual(self.stock(), {}, why)


if __name__ == "__main__":
    unittest.main()
