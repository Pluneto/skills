import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from giftcards.server import Server

NOON = 1772366400


class ServerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.set_time(NOON)
        os.environ["GIFTCARDS_CLOCK"] = str(self.folder / "clock")
        self.addCleanup(os.environ.pop, "GIFTCARDS_CLOCK", None)
        self.server = Server(self.folder / "cards.db", {"h": "harbour", "m": "market"}, 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def set_time(self, seconds):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(seconds))
        fresh.replace(self.folder / "clock")

    def send(self, method, path, body=None, secret="h", **headers):
        data = None if body is None else json.dumps(body).encode()
        headers = {name.replace("_", "-"): value for name, value in headers.items()}
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, method=method,
                                         headers={"Authorization": f"Bearer {secret}", **headers})
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, json.loads(answer.read()), answer.headers
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read()), error.headers

    def call(self, *args, **more):
        return self.send(*args, **more)[:2]

    def card(self, amount=5000):
        return self.call("POST", "/cards", {"amount_cents": amount})[1]["code"]

    def balance(self, code):
        return self.call("GET", f"/cards/{code}")[1]["balance_cents"]

    def test_redeem_and_topup(self):
        code = self.card()
        self.assertEqual(self.call("POST", f"/cards/{code}/redeem", {"amount_cents": 1200})[1]["balance_cents"], 3800)
        self.assertEqual(self.call("POST", f"/cards/{code}/topup", {"amount_cents": 200})[1]["balance_cents"], 4000)
        kinds = [entry["kind"] for entry in self.call("GET", f"/cards/{code}/entries")[1]["entries"]]
        self.assertEqual(kinds, ["issue", "redeem", "topup"])

    def test_insufficient_balance(self):
        code = self.card(100)
        self.assertEqual(self.call("POST", f"/cards/{code}/redeem", {"amount_cents": 101}),
                         (409, {"error": "insufficient_balance"}))

    def test_transfer(self):
        a, b = self.card(1000), self.card(500)
        status, body = self.call("POST", "/transfers", {"from": a, "to": b, "amount_cents": 400})
        self.assertEqual((status, body["from"]["balance_cents"], body["to"]["balance_cents"]), (200, 600, 900))

    def test_report_per_shop(self):
        code = self.card(1000)
        self.call("POST", f"/cards/{code}/redeem", {"amount_cents": 300}, secret="m")
        report = self.call("GET", "/report?day=2026-03-01", secret="m")[1]
        self.assertEqual((report["shop"], report["issued"], report["redeemed"]), ("market", 0, 300))

    def test_errors(self):
        self.assertEqual(self.call("POST", "/cards", {"amount_cents": True}), (422, {"error": "invalid_amount"}))
        self.assertEqual(self.call("GET", "/cards/none"), (404, {"error": "not_found"}))
        self.assertEqual(self.call("GET", "/cards/none", secret="x"), (401, {"error": "unauthorized"}))
