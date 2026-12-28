import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from boxoffice import clock
from boxoffice.app import Server

START = clock.from_text("2026-03-01T12:00:00Z")


class Api(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.clock = self.folder / "clock"
        self.set_time(START)
        os.environ["BOXOFFICE_CLOCK"] = str(self.clock)
        self.addCleanup(os.environ.pop, "BOXOFFICE_CLOCK", None)
        self.server = Server(self.folder / "test.db", 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def set_time(self, seconds):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(seconds))
        fresh.replace(self.clock)

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, json.loads(answer.read() or b"null")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read() or b"null")

    def show(self, **changes):
        body = {"title": "Hamlet", "starts_at": "2026-03-01T19:30:00Z", "capacity": 20, "price_cents": 1500, **changes}
        status, show = self.call("POST", "/shows", body)
        self.assertEqual(status, 201)
        return show["id"]

    def test_order_takes_seats(self):
        show = self.show()
        status, order = self.call("POST", f"/shows/{show}/orders", {"email": " Ann@x.test", "quantity": 2})
        self.assertEqual((status, order["total_cents"], order["email"]), (201, 3000, "ann@x.test"))
        _, after = self.call("GET", f"/shows/{show}")
        self.assertEqual((after["sold"], after["available"]), (2, 18))

    def test_sold_out(self):
        show = self.show(capacity=2)
        self.assertEqual(self.call("POST", f"/shows/{show}/orders", {"email": "a@x.test", "quantity": 3}),
                         (409, {"error": "sold_out"}))

    def test_cancel_returns_seats(self):
        show = self.show()
        _, order = self.call("POST", f"/shows/{show}/orders", {"email": "a@x.test", "quantity": 2})
        status, cancelled = self.call("DELETE", f"/orders/{order['id']}")
        self.assertEqual((status, cancelled["status"]), (200, "cancelled"))
        self.assertEqual(self.call("GET", f"/shows/{show}")[1]["available"], 20)

    def test_sales_close_at_start(self):
        show = self.show()
        self.set_time(clock.from_text("2026-03-01T19:30:00Z"))
        self.assertEqual(self.call("POST", f"/shows/{show}/orders", {"email": "a@x.test", "quantity": 1}),
                         (409, {"error": "sales_closed"}))

    def test_capacity_stays_above_sold(self):
        show = self.show()
        self.call("POST", f"/shows/{show}/orders", {"email": "a@x.test", "quantity": 4})
        self.assertEqual(self.call("PATCH", f"/shows/{show}", {"capacity": 3})[0], 409)
        self.assertEqual(self.call("PATCH", f"/shows/{show}", {"capacity": 4})[0], 200)

    def test_doorlist_joins_orders_of_one_buyer(self):
        show = self.show()
        for email in ("b@x.test", "a@x.test", "B@x.test"):
            self.call("POST", f"/shows/{show}/orders", {"email": email, "quantity": 1})
        self.assertEqual(self.call("GET", f"/shows/{show}/doorlist")[1]["doorlist"],
                         [{"email": "a@x.test", "seats": 1}, {"email": "b@x.test", "seats": 2}])

    def test_input_checks(self):
        show = self.show()
        for body, code in (({"email": "a@x.test", "quantity": True}, "invalid_quantity"),
                           ({"email": "nobody", "quantity": 1}, "invalid_email")):
            self.assertEqual(self.call("POST", f"/shows/{show}/orders", body), (422, {"error": code}))
        self.assertEqual(self.call("GET", "/shows/99"), (404, {"error": "not_found"}))

    def hold(self, show, email="a@x.test", quantity=2):
        status, hold = self.call("POST", f"/shows/{show}/holds", {"email": email, "quantity": quantity})
        self.assertEqual(status, 201)
        return hold

    def test_hold_then_confirm_at_old_price(self):
        show = self.show()
        hold = self.hold(show)
        self.assertEqual((hold["expires_at"], hold["status"]), ("2026-03-01T12:10:00Z", "held"))
        self.call("PATCH", f"/shows/{show}", {"price_cents": 9900})
        status, order = self.call("POST", f"/holds/{hold['id']}/confirm")
        self.assertEqual((status, order["total_cents"]), (201, 3000))
        self.assertEqual(self.call("POST", f"/holds/{hold['id']}/confirm"), (200, order))
        self.assertEqual(self.call("DELETE", f"/holds/{hold['id']}")[0], 409)

    def test_hold_expires(self):
        show = self.show(capacity=2)
        hold = self.hold(show)
        self.assertEqual(self.call("POST", f"/shows/{show}/orders", {"email": "b@x.test", "quantity": 1})[0], 409)
        self.set_time(START + 600)
        self.assertEqual(self.call("GET", f"/shows/{show}")[1]["available"], 2)
        self.assertEqual(self.call("POST", f"/holds/{hold['id']}/confirm"), (410, {"error": "hold_expired"}))

    def test_release(self):
        show = self.show()
        hold = self.hold(show)
        self.assertEqual(self.call("DELETE", f"/holds/{hold['id']}"), (204, None))
        self.assertEqual(self.call("POST", f"/holds/{hold['id']}/confirm")[0], 404)
        self.assertEqual(self.call("GET", f"/shows/{show}")[1]["held"], 0)

    def test_buyer_limit(self):
        show = self.show()
        self.hold(show, quantity=4)
        self.assertEqual(self.call("POST", f"/shows/{show}/orders", {"email": "A@x.test", "quantity": 3}),
                         (409, {"error": "limit_reached"}))
        self.assertEqual(self.call("POST", f"/shows/{show}/orders", {"email": "A@x.test", "quantity": 2})[0], 201)

    def test_no_overselling_at_once(self):
        show = self.show(capacity=10)
        seats = []

        def buy(number):
            kind = "holds" if number % 2 else "orders"
            status, _ = self.call("POST", f"/shows/{show}/{kind}", {"email": f"{number}@x.test", "quantity": 1})
            seats.append(status == 201)

        threads = [threading.Thread(target=buy, args=(number,)) for number in range(30)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sum(seats), 10)
        self.assertEqual(self.call("GET", f"/shows/{show}")[1]["available"], 0)
