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
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def seconds(text):
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


NOON = seconds("2026-03-01T12:00:00Z")
CURTAIN = seconds("2026-03-01T19:30:00Z")
OLD_DATABASE = """
CREATE TABLE shows (id INTEGER PRIMARY KEY, title TEXT NOT NULL, starts_at INTEGER NOT NULL,
    capacity INTEGER NOT NULL, price_cents INTEGER NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, show_id INTEGER NOT NULL REFERENCES shows(id), email TEXT NOT NULL,
    quantity INTEGER NOT NULL, total_cents INTEGER NOT NULL, created_at INTEGER NOT NULL);
"""


class Holds(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "box.db"
        self.base = None
        self.at(NOON)

    def at(self, moment):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(moment))
        fresh.replace(self.folder / "clock")

    def serve(self):
        process = subprocess.Popen([sys.executable, "-m", "boxoffice", "--db", str(self.db), "--port", "0"],
                                   cwd=PROJECT, stdout=subprocess.PIPE, text=True,
                                   env={**os.environ, "BOXOFFICE_CLOCK": str(self.folder / "clock")})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return re.search(r"http://\S+", process.stdout.readline()).group()

    def call(self, method, path, body=None, base=None):
        self.base = self.base or self.serve()
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request((base or self.base) + path, data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.status, json.loads(answer.read() or b"null")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read() or b"null")

    def new_show(self, capacity=20, price=1500):
        status, show = self.call("POST", "/shows", {"title": "Hamlet", "starts_at": "2026-03-01T19:30:00Z",
                                                    "capacity": capacity, "price_cents": price})
        self.assertEqual(status, 201)
        return show["id"]

    def order(self, show, email="ann@x.test", quantity=1, base=None):
        return self.call("POST", f"/shows/{show}/orders", {"email": email, "quantity": quantity}, base)

    def try_hold(self, show, email="ann@x.test", quantity=1, base=None):
        status, body = self.call("POST", f"/shows/{show}/holds", {"email": email, "quantity": quantity}, base)
        return 201 if status == 200 else status, body

    def hold(self, *args, **more):
        status, hold = self.try_hold(*args, **more)
        self.assertEqual(status, 201, hold)
        return hold

    def confirm(self, hold, base=None):
        return self.call("POST", f"/holds/{hold['id']}/confirm", base=base)

    def seats(self, show):
        body = self.call("GET", f"/shows/{show}")[1]
        return body["sold"], body.get("held", body["capacity"] - body["sold"] - body["available"]), body["available"]

    def test_hold_answer(self):
        show = self.new_show()
        status, hold = self.call("POST", f"/shows/{show}/holds", {"email": " Ann@X.test", "quantity": 2})
        self.assertEqual(status, 201)
        self.assertEqual(hold["email"].strip().lower(), "ann@x.test")
        self.assertEqual({name: hold[name] for name in ("show_id", "quantity", "expires_at", "status")},
                         {"show_id": show, "quantity": 2,
                          "expires_at": "2026-03-01T12:10:00Z", "status": "held"})

    def test_held_seats_are_not_for_sale(self):
        show = self.new_show(capacity=5)
        self.hold(show, quantity=3)
        self.assertEqual(self.seats(show), (0, 3, 2))
        listed = self.call("GET", "/shows")[1]["shows"][0]
        self.assertEqual((listed["held"], listed["available"]), (3, 2))
        self.assertEqual(self.order(show, "bob@x.test", 3), (409, {"error": "sold_out"}))
        self.assertEqual(self.try_hold(show, "bob@x.test", 3)[0], 409)

    def test_hold_lasts_until_expires_at(self):
        show = self.new_show(capacity=3)
        self.hold(show, quantity=3)
        self.at(NOON + 599)
        self.assertEqual(self.seats(show), (0, 3, 0))
        self.at(NOON + 600)
        self.assertEqual(self.seats(show), (0, 0, 3))
        self.assertEqual(self.order(show, "bob@x.test", 3)[0], 201)

    def test_confirm_makes_a_paid_order(self):
        show = self.new_show()
        status, order = self.confirm(self.hold(show, quantity=2))
        self.assertEqual((status, order["show_id"], order["email"], order["quantity"], order["total_cents"],
                          order["status"]), (201, show, "ann@x.test", 2, 3000, "paid"))
        self.assertEqual(self.call("GET", f"/orders/{order['id']}"), (200, order))
        self.assertEqual(self.seats(show), (2, 0, 18))

    def test_confirm_again_later(self):
        show = self.new_show()
        hold = self.hold(show, quantity=2)
        _, order = self.confirm(hold)
        self.assertEqual(self.confirm(hold), (200, order))
        self.at(NOON + 3600)
        self.assertEqual(self.confirm(hold), (200, order))
        self.assertEqual(self.seats(show), (2, 0, 18))

    def test_confirm_again_after_cancelling_the_order(self):
        show = self.new_show()
        hold = self.hold(show, quantity=2)
        _, order = self.confirm(hold)
        self.call("DELETE", f"/orders/{order['id']}")
        status, again = self.confirm(hold)
        self.assertEqual((status, again["id"]), (200, order["id"]))
        self.assertEqual(self.call("GET", f"/orders/{order['id']}")[1]["status"], "cancelled")
        self.assertEqual(self.seats(show), (0, 0, 20))

    def test_expired_hold_cannot_be_confirmed(self):
        show = self.new_show()
        hold = self.hold(show, quantity=2)
        self.at(NOON + 600)
        self.assertEqual(self.confirm(hold), (410, {"error": "hold_expired"}))
        self.assertEqual(self.seats(show), (0, 0, 20))

    def test_released_hold_is_unknown(self):
        show = self.new_show()
        hold = self.hold(show, quantity=2)
        self.assertEqual(self.call("DELETE", f"/holds/{hold['id']}"), (204, None))
        self.assertEqual(self.seats(show), (0, 0, 20))
        self.assertEqual(self.confirm(hold), (404, {"error": "not_found"}))
        self.assertEqual(self.call("DELETE", f"/holds/{hold['id']}"), (404, {"error": "not_found"}))

    def test_released_hold_stays_unknown_when_others_follow(self):
        show = self.new_show()
        hold = self.hold(show)
        self.call("DELETE", f"/holds/{hold['id']}")
        self.hold(show, "bob@x.test")
        self.assertEqual(self.confirm(hold), (404, {"error": "not_found"}))

    def test_confirmed_hold_cannot_be_released(self):
        show = self.new_show()
        hold = self.hold(show, quantity=2)
        self.confirm(hold)
        self.assertEqual(self.call("DELETE", f"/holds/{hold['id']}"), (409, {"error": "already_confirmed"}))
        self.assertEqual(self.seats(show), (2, 0, 18))

    def test_price_of_the_hold(self):
        show = self.new_show(price=1500)
        hold = self.hold(show, quantity=2)
        self.call("PATCH", f"/shows/{show}", {"price_cents": 2500})
        self.assertEqual(self.confirm(hold)[1]["total_cents"], 3000)
        self.assertEqual(self.order(show, "bob@x.test")[1]["total_cents"], 2500)

    def test_limit_counts_orders_and_holds(self):
        show, other = self.new_show(), self.new_show()
        self.order(show, "ann@x.test", 3)
        self.hold(show, "Ann@x.test ", 2)
        self.assertEqual(self.try_hold(show, "ann@x.test", 2), (409, {"error": "limit_reached"}))
        self.assertEqual(self.order(show, "ANN@x.test", 2), (409, {"error": "limit_reached"}))
        self.assertEqual(self.order(show, "ann@x.test", 1)[0], 201)
        self.assertEqual(self.order(other, "ann@x.test", 6)[0], 201)

    def test_limit_forgets_cancelled_and_expired(self):
        show = self.new_show()
        _, order = self.order(show, quantity=3)
        self.hold(show, quantity=3)
        self.call("DELETE", f"/orders/{order['id']}")
        self.assertEqual(self.try_hold(show, quantity=4)[0], 409)
        self.at(NOON + 600)
        self.assertEqual(self.try_hold(show, quantity=6)[0], 201)

    def test_limit_goes_before_sold_out(self):
        show = self.new_show(capacity=4)
        self.assertEqual(self.try_hold(show, quantity=7), (409, {"error": "limit_reached"}))
        self.assertEqual(self.order(show, quantity=7), (409, {"error": "limit_reached"}))

    def test_full_hold_of_the_last_seats_can_be_confirmed(self):
        show = self.new_show(capacity=6)
        self.assertIn(self.confirm(self.hold(show, quantity=6))[0], (200, 201))

    def test_capacity_counts_held_seats(self):
        show = self.new_show()
        self.order(show, quantity=2)
        self.hold(show, quantity=3)
        self.assertEqual(self.call("PATCH", f"/shows/{show}", {"capacity": 4}), (409, {"error": "capacity_too_low"}))
        self.assertEqual(self.call("PATCH", f"/shows/{show}", {"capacity": 5})[0], 200)

    def test_nothing_is_sold_after_the_start(self):
        show = self.new_show()
        self.at(CURTAIN - 300)
        hold = self.hold(show, quantity=2)
        self.at(CURTAIN)
        self.assertEqual(self.confirm(hold), (409, {"error": "sales_closed"}))
        self.assertEqual(self.seats(show)[0], 0)

    def test_doorlist_has_paid_seats_only(self):
        show = self.new_show()
        self.hold(show, "ann@x.test", 2)
        self.confirm(self.hold(show, "bob@x.test", 1))
        self.assertEqual(self.call("GET", f"/shows/{show}/doorlist"),
                         (200, {"doorlist": [{"email": "bob@x.test", "seats": 1}]}))

    def test_hold_input_rules(self):
        show = self.new_show()
        for quantity in (True, 2.0, "2", 0, None):
            self.assertEqual(self.try_hold(show, quantity=quantity), (422, {"error": "invalid_quantity"}))
        self.assertEqual(self.try_hold(show, "ann"), (422, {"error": "invalid_email"}))
        self.assertEqual(self.try_hold(999), (404, {"error": "not_found"}))

    def test_old_database(self):
        db = sqlite3.connect(self.db)
        db.executescript(OLD_DATABASE)
        db.execute("INSERT INTO shows VALUES (1, 'Macbeth', ?, 10, 1000)", (CURTAIN,))
        db.execute("INSERT INTO orders VALUES (1, 1, ' Ann@X.test', 5, 5000, ?)", (NOON - 9000,))
        db.commit()
        db.close()
        self.assertEqual(self.seats(1), (5, 0, 5))
        self.assertEqual(self.try_hold(1, "ann@x.test", 2), (409, {"error": "limit_reached"}))
        self.assertIn(self.confirm(self.hold(1, "ann@x.test", 1))[0], (200, 201))
        self.assertEqual(self.seats(1), (6, 0, 4))

    def test_two_processes_never_oversell(self):
        show = self.new_show(capacity=25)
        bases = [self.base, self.serve()]

        def buy(number):
            action = self.order if number % 3 else self.try_hold
            quantity = 1 + number % 2
            status, body = action(show, f"buyer{number}@x.test", quantity, base=bases[number // 2 % 2])
            self.assertIn(status, (201, 409), body)
            return quantity if status == 201 else 0

        with ThreadPoolExecutor(16) as pool:
            taken = sum(pool.map(buy, range(60)))
        sold, held, available = self.seats(show)
        self.assertEqual((sold + held, available), (taken, 25 - taken))
        self.assertEqual(taken, 25)

    def test_buyer_limit_under_parallel_requests(self):
        show = self.new_show(capacity=100)
        bases = [self.base, self.serve()]

        def buy(number):
            action = self.order if number % 2 else self.try_hold
            return action(show, "ann@x.test", 1, base=bases[number // 2 % 2])[0]

        with ThreadPoolExecutor(12) as pool:
            answers = list(pool.map(buy, range(24)))
        self.assertEqual((answers.count(201), answers.count(409)), (6, 18))

    def test_parallel_confirms_make_one_order(self):
        show = self.new_show()
        bases = [self.base, self.serve()]
        for number in range(3):
            hold = self.hold(show, f"buyer{number}@x.test", 2)
            with ThreadPoolExecutor(8) as pool:
                answers = list(pool.map(lambda n: self.confirm(hold, bases[n % 2]), range(8)))
            self.assertEqual(sorted(status for status, _ in answers), [200] * 7 + [201])
            self.assertEqual(len({order["id"] for _, order in answers}), 1)
        self.assertEqual(self.seats(show), (6, 0, 14))
