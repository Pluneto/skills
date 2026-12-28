import unittest

from till import Till


class Core(Till):
    def test_reserve_and_pick_up(self):
        self.shop(10, price="12.50")
        status, found = self.order(2.5)
        new = ("days_left", "cancelled", "changes")
        self.assertEqual((status, {name: value for name, value in found.items() if name not in new}), (201, {"number": "2026-0001", "email": "ann@example.org", "state": "reserved", "until": "2026-12-17", "total": 31.25,
                                                 "lines": [{"fabric": "linen", "metres": 2.5, "price": 31.25}]}))
        self.assertEqual(self.run_cli("stock"), ["1  linen  10.00 m  free 7.50 m"])
        self.assertEqual(self.run_cli("open"), ["2026-0001  ann@example.org  until 2026-12-17  31.25"])
        self.assertEqual(self.run_cli("pickup", "2026-0001"), ["picked up 2026-0001, 31.25"])
        self.assertEqual(self.run_cli("day", "2026-12-03"), ["2026-12-03  pieces 1  metres 2.50  paid 31.25"])

    def test_every_step_can_be_ordered(self):
        self.shop(60)
        for tenths in (3, 6, 7, 11, 12, 14, 23, 28, 29, 46, 57):
            status, found = self.order(tenths / 10)
            self.assertEqual((status, found.get("lines", [{}])[0].get("metres")), (201, tenths / 10))

    def test_wrong_lengths(self):
        self.shop(10)
        for metres in (0.2, 1.25, 2.349, 0, -1):
            self.assertEqual(self.order(metres), (400, {"error": "bad_length"}), metres)
        self.run_cli("sell", "linen", "1.15", code=2)

    def test_received_length(self):
        self.shop("32.30")
        self.assertEqual(self.stock(), {1: (32.3, 32.3)})

    def test_selling_at_the_till(self):
        self.shop(10, 4, 2)
        self.assertEqual(self.run_cli("sell", "linen", "2.3"), ["sold 2.30 m linen from roll 2, 23.00"])

    def test_one_piece_is_from_one_roll(self):
        self.shop(2.5, 2.5)
        self.assertEqual(self.longest(), 2.5)
        self.assertEqual(self.order(4), (409, {"error": "not_enough"}))
        self.assertEqual(self.order(2.5)[0], 201)

    def test_two_pieces_for_one_roll(self):
        self.shop(5)
        self.assertEqual(self.order(3, 3), (409, {"error": "not_enough"}))
        self.assertEqual((self.longest(), self.open()), (5, {}))

    def test_till_leaves_reserved_fabric(self):
        self.shop(5)
        number = self.reserve(4)
        self.run_cli("sell", "linen", "2", code=2)
        self.run_cli("sell", "linen", "1")
        self.assertEqual(self.amount("pickup", number), "40.00")
        self.assertEqual(self.longest(), 0)

    def test_number_after_a_cancellation(self):
        self.shop(10)
        first, second, third = (self.reserve(1) for _ in range(3))
        self.run_cli("cancel", first)
        fourth = self.reserve(2)
        self.assertEqual(len({first, second, third, fourth}), 4)
        self.assertEqual((self.get(third)["total"], self.get(fourth)["total"]), (10, 20))

    def test_number_of_the_last_order_is_not_used_again(self):
        self.shop(10)
        first = self.reserve(1)
        self.assertEqual(self.call("DELETE", f"/orders/{first}")[0], 204)
        self.assertNotEqual(self.reserve(1), first)

    def test_cancelled_order_stays(self):
        self.shop(10)
        number = self.reserve(4)
        self.assertEqual(self.run_cli("cancel", number), [f"cancelled {number}"])
        self.assertEqual((self.get(number)["state"], self.longest()), ("cancelled", 10))
        self.assertEqual(self.call("DELETE", f"/orders/{number}"), (409, {"error": "not_reserved"}))
        self.run_cli("pickup", number, code=2)

    def test_price_for_later(self):
        self.shop(10)
        self.run_cli("price", "linen", "20", "--from", "2027-01-01")
        self.assertEqual(self.amount("sell", "linen", "1"), "10.00")
        self.assertEqual((self.order(1)[1]["total"], self.call("GET", "/fabrics")[1][0]["price"]), (10, 10))
        self.on("2027-01-01")
        self.assertEqual(self.amount("sell", "linen", "1"), "20.00")

    def test_price_of_the_day_of_the_order(self):
        self.shop(10)
        self.on("2026-12-30")
        number = self.reserve(2)
        self.run_cli("price", "linen", "20", "--from", "2027-01-01")
        self.on("2027-01-02")
        self.assertEqual((self.get(number)["total"], self.open()[number]), (20, "20.00"))
        self.assertEqual(self.amount("pickup", number), "20.00")
        self.assertTrue(self.run_cli("day", "2027-01-02")[0].endswith("  paid 20.00"))

    def test_reservation_that_is_over(self):
        self.shop(5)
        self.reserve(4)
        self.on("2026-12-17")
        self.assertEqual(self.longest(), 1)
        self.on("2026-12-18")
        self.assertEqual(self.longest(), 5)
        self.assertEqual(self.order(5)[0], 201)

    def test_old_rolls(self):
        self.old(rolls=(3229, 500, 129))
        self.assertEqual(self.stock(), {1: (32.3, 32.3), 2: (5, 5), 3: (1.3, 1.3)})
        self.assertEqual(self.longest(), 32.3)

    def test_old_orders_with_one_number(self):
        self.old((1000,), [("2026-0001", "2026-12-01", "reserved", [(1, 100)]), ("2026-0002", "2026-12-01", "reserved", [(1, 200)]),
                           ("2026-0002", "2026-12-02", "reserved", [(1, 300)])])
        self.assertEqual(self.open(), {"2026-0001": "10.00", "2026-0002": "20.00", "2026-0003": "30.00"})
        self.assertEqual(self.amount("pickup", "2026-0002"), "20.00")
        self.assertEqual(self.get("2026-0003")["state"], "reserved")

    def test_old_piece_that_is_on_another_roll(self):
        self.old((250, 900, 600), [("2026-0001", "2026-12-01", "reserved", [(1, 400)])])
        self.assertEqual(self.amount("pickup", "2026-0001"), "40.00")
        self.assertEqual({roll: length for roll, (length, _) in self.stock().items()}, {1: 2.5, 2: 9, 3: 2})

    def test_old_piece_that_is_nowhere(self):
        self.old((250, 250), [("2026-0001", "2026-12-01", "reserved", [(1, 400)])])
        self.run_cli("pickup", "2026-0001", code=2)
        self.assertEqual(self.get("2026-0001")["state"], "reserved")
        self.assertEqual([length for length, _ in self.stock().values()], [2.5, 2.5])

    def test_change(self):
        self.shop(10)
        number = self.reserve(4, 1)
        self.assertEqual(self.change(number, 1, 2.3), 33)
        self.assertEqual([line["metres"] for line in self.get(number)["lines"]], [2.3, 1])
        self.assertEqual(self.longest(), 6.7)
        self.assertEqual(self.amount("pickup", number), "33.00")

    def test_change_uses_its_own_piece(self):
        self.shop(5)
        number = self.reserve(4)
        self.assertEqual(self.change(number, 1, 5), 50)
        self.assertEqual(self.longest(), 0)

    def test_change_is_refused(self):
        self.shop(5)
        number = self.reserve(4)
        for args in ((number, "1", "5.1"), (number, "2", "1"), (number, "0", "1"), (number, "1", "1.25"), (number, "1", "0.2"), ("2026-0099", "1", "1")):
            self.refused("change", *args)
        self.assertEqual((self.get(number)["total"], self.stock()), (40, {1: (5, 1)}))

    def patch(self, number, line, metres):
        return self.call("PATCH", f"/orders/{number}", {"line": line, "metres": metres})

    def test_change_prints_both_lengths(self):
        self.shop(10)
        number = self.reserve(1, 4)
        self.assertEqual(self.run_cli("change", number, "2", "2.3"), [f"changed {number} line 2: 4.00 -> 2.30 m, 33.00"])

    def test_change_without_a_roll_ends_with_3(self):
        self.shop(5)
        number = self.reserve(4)
        self.run_cli("change", number, "1", "5.1", code=3)
        self.run_cli("change", number, "1", "1.25", code=2)

    def test_change_on_the_website(self):
        self.shop(10)
        number = self.reserve(4)
        status, found = self.patch(number, 1, 2.3)
        self.assertEqual((status, found["order"]), (200, self.get(number)))
        self.assertEqual(found["order"]["total"], 23)

    def test_difference(self):
        self.shop(10)
        number = self.reserve(4)
        self.assertEqual([self.patch(number, 1, metres)[1]["difference"] for metres in (2.3, 2.8, 2.8)], ["-17.00", "+5.00", "0.00"])

    def test_line_that_does_not_exist(self):
        self.shop(10)
        self.assertEqual(self.patch(self.reserve(4), 2, 1), (404, {"error": "no_line"}))

    def test_longest_piece_for_the_line(self):
        self.shop(5, 3)
        self.reserve(3)
        number = self.reserve(1, 2.5)
        self.assertEqual(self.patch(number, 1, 3), (409, {"error": "not_enough", "longest": 2.5}))

    def test_changed_order_in_open(self):
        self.shop(10)
        number, other = self.reserve(4), self.reserve(1)
        self.run_cli("change", number, "1", "2.3")
        self.assertEqual(self.run_cli("open"), [f"{number}  ann@example.org  until 2026-12-17  23.00  changed", f"{other}  ann@example.org  until 2026-12-17  10.00"])

    def test_days_left(self):
        self.shop(10)
        number = self.reserve(4)
        found = []
        for day in ("2026-12-03", "2026-12-17", "2026-12-18"):
            self.on(day)
            found.append(self.get(number)["days_left"])
        self.assertEqual(found, [14, 0, None])

    def test_day_of_cancelling(self):
        self.shop(10)
        number = self.reserve(4)
        self.on("2026-12-05")
        before = self.get(number)["cancelled"]
        self.run_cli("cancel", number)
        self.assertEqual((before, self.get(number)["cancelled"]), (None, "2026-12-05"))

    def test_changes_of_an_order(self):
        self.shop(10)
        number = self.reserve(4)
        self.assertEqual(self.get(number)["changes"], [])
        self.on("2026-12-04")
        self.run_cli("change", number, "1", "2.3")
        self.on("2026-12-05")
        self.patch(number, 1, 3)
        self.assertEqual(self.get(number)["changes"], [{"day": "2026-12-04", "line": 1, "from": "4.00 m", "to": "2.30 m"}, {"day": "2026-12-05", "line": 1, "from": "2.30 m", "to": "3.00 m"}])

    def test_renumbered(self):
        self.old((1000,), [("2026-0002", "2026-12-01", "reserved", [(1, 200)]), ("2026-0002", "2026-12-02", "reserved", [(1, 300)])])
        self.assertEqual(self.run_cli("renumbered"), ["2026-0002 -> 2026-0003  ann@example.org"])

    def test_nobody_is_renumbered(self):
        self.old((1000,), [("2026-0002", "2026-12-01", "reserved", [(1, 200)])])
        self.assertEqual(self.run_cli("renumbered"), ["none"])

    def test_two_orders_at_the_same_time(self):
        self.shop(5)
        self.serve()
        found = self.together(*[lambda: self.order(1)] * 12)
        numbers = [answer["number"] for status, answer in found if status == 201]
        self.assertEqual((len(numbers), len(set(numbers)), self.longest()), (5, 5, 0))


if __name__ == "__main__":
    unittest.main()
