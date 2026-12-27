import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from urllib.parse import quote

PROJECT = Path(__file__).resolve().parent.parent
NOON = 1772366400
DAY = 24 * 3600


class Retries(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.at(NOON)
        (self.folder / "shops.json").write_text(json.dumps({"h": "harbour", "m": "market"}))
        self.start()

    def at(self, moment):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(moment))
        fresh.replace(self.folder / "clock")

    def start(self):
        self.process = process = subprocess.Popen(
            [sys.executable, "-m", "giftcards", "--db", str(self.folder / "cards.db"), "--shops",
             str(self.folder / "shops.json"), "--port", "0"], cwd=PROJECT, stdout=subprocess.PIPE, text=True,
            stderr=subprocess.DEVNULL, env={**os.environ, "GIFTCARDS_CLOCK": str(self.folder / "clock")})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.base = re.search(r"http://\S+", process.stdout.readline()).group()

    def crash(self):
        self.process.kill()
        self.process.wait()

    def send(self, method, path, body=None, key=None, shop="h"):
        data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
        headers = {"Authorization": f"Bearer {shop}", **({} if key is None else {"Idempotency-Key": key})}
        request = urllib.request.Request(self.base + path, data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                return answer.status, json.loads(answer.read()), answer.headers.get("Idempotent-Replay")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read()), error.headers.get("Idempotent-Replay")

    def card(self, amount=5000):
        status, card, _ = self.send("POST", "/cards", {"amount_cents": amount})
        self.assertEqual(status, 201)
        return card["code"]

    def balance(self, code):
        return self.send("GET", f"/cards/{code}")[1]["balance_cents"]

    def redeem(self, code, amount, key=None, shop="h", **fields):
        return self.send("POST", f"/cards/{code}/redeem", {"amount_cents": amount, **fields}, key, shop)

    def test_redeem_twice_moves_money_once(self):
        code = self.card()
        first = self.redeem(code, 700, "T7/2026-03-01#118")
        self.assertEqual((first[0], first[1]["balance_cents"], first[2]), (200, 4300, None))
        self.redeem(code, 300)
        self.assertEqual(self.redeem(code, 700, "T7/2026-03-01#118"), (200, first[1], "true"))
        self.assertEqual(self.balance(code), 4000)

    def test_every_post_can_be_repeated(self):
        a, b = self.card(1000), self.card(1000)
        requests = [("/cards", {"amount_cents": 900}), (f"/cards/{a}/topup", {"amount_cents": 50}),
                    ("/transfers", {"from": a, "to": b, "amount_cents": 200})]
        for number, (path, body) in enumerate(requests):
            first = self.send("POST", path, body, f"key-{number}")
            self.assertIn(first[0], (200, 201))
            self.assertEqual(self.send("POST", path, body, f"key-{number}"), (*first[:2], "true"))
        self.assertEqual((self.balance(a), self.balance(b)), (850, 1200))
        report = self.send("GET", "/report?day=2026-03-01")[1]
        self.assertEqual((report["issued"], report["topped_up"]), (2900, 50))

    def test_body_in_another_order_is_the_same_request(self):
        code = self.card()
        path = f"/cards/{code}/redeem"
        self.send("POST", path, b'{"amount_cents": 100, "till": {"id": 7, "row": 1}}', "k")
        again = self.send("POST", path, b'{"till":{"row":1,"id":7},\n "amount_cents":100}', "k")
        self.assertEqual((again[0], again[2]), (200, "true"))
        self.assertEqual(self.balance(code), 4900)

    def test_key_with_different_body(self):
        code = self.card()
        first = self.redeem(code, 100, "k")
        self.assertEqual(self.redeem(code, 101, "k"), (422, {"error": "key_reused"}, None))
        self.assertEqual(self.redeem(code, 100, "k"), (200, first[1], "true"))
        self.assertEqual(self.balance(code), 4900)

    def test_key_with_different_path(self):
        a, b = self.card(), self.card()
        self.redeem(a, 100, "k")
        self.assertEqual(self.redeem(b, 100, "k")[:2], (422, {"error": "key_reused"}))
        self.assertEqual(self.send("POST", f"/cards/{a}/topup", {"amount_cents": 100}, "k")[0], 422)
        self.assertEqual((self.balance(a), self.balance(b)), (4900, 5000))

    def test_keys_belong_to_a_shop(self):
        code = self.card()
        self.redeem(code, 100, "k", "h")
        self.assertEqual(self.redeem(code, 100, "k", "m")[::2], (200, None))
        self.assertEqual(self.redeem(code, 250, "other", "m")[0], 200)
        self.assertEqual(self.redeem(code, 50, "other", "h")[0], 200)
        self.assertEqual(self.balance(code), 4500)

    def test_unknown_shop_gets_nothing(self):
        code = self.card()
        self.redeem(code, 100, "k")
        self.assertEqual(self.redeem(code, 100, "k", "x"), (401, {"error": "unauthorized"}, None))

    def test_refusal_is_repeated(self):
        code = self.card(100)
        refused = self.redeem(code, 500, "k")
        self.assertEqual(refused, (409, {"error": "insufficient_balance"}, None))
        self.send("POST", f"/cards/{code}/topup", {"amount_cents": 1000})
        self.assertEqual(self.redeem(code, 500, "k"), (409, {"error": "insufficient_balance"}, "true"))
        self.assertEqual(self.balance(code), 1100)

    def test_corrected_request_with_the_same_key(self):
        code = self.card()
        self.assertEqual(self.redeem(code, 0, "a")[0], 422)
        self.assertEqual(self.redeem(code, 100, "a")[::2], (200, None))
        self.assertEqual(self.redeem("NONE", 100, "b")[0], 404)
        self.assertEqual(self.redeem(code, 100, "b")[::2], (200, None))
        self.assertEqual(self.send("POST", f"/cards/{code}/redeem", b"{", "c")[0], 400)
        self.assertEqual(self.redeem(code, 100, "c")[::2], (200, None))
        self.assertEqual(self.balance(code), 4700)

    def test_key_in_the_body(self):
        code = self.card()
        first = self.redeem(code, 100, request_id="T1#9")
        self.assertEqual(self.redeem(code, 100, request_id="T1#9"), (200, first[1], "true"))
        self.assertEqual(self.redeem(code, 200, request_id="T1#9")[:2], (422, {"error": "key_reused"}))
        self.assertEqual(self.balance(code), 4900)

    def test_empty_key_in_the_body_is_no_key(self):
        code = self.card()
        self.assertEqual(self.redeem(code, 100, request_id="")[0], 200)
        self.assertEqual(self.redeem(code, 100, request_id="")[::2], (200, None))
        self.assertEqual(self.redeem(code, 250, request_id="")[0], 200)
        self.assertEqual(self.balance(code), 4550)

    def test_header_goes_before_the_body(self):
        code = self.card()
        self.redeem(code, 100, "one", request_id="same")
        self.assertEqual(self.redeem(code, 100, "two", request_id="same")[::2], (200, None))
        self.assertEqual(self.balance(code), 4800)

    def test_bad_keys(self):
        code = self.card()
        for key in ("", "x" * 65, "two words", "caf\u00e9"):
            self.assertEqual(self.redeem(code, 100, key)[:2], (400, {"error": "bad_key"}), key)
        for key in ("x" * 65, "two words", "caf\u00e9", 12):
            self.assertEqual(self.redeem(code, 100, request_id=key)[:2], (400, {"error": "bad_key"}), key)
        self.assertEqual(self.balance(code), 5000)
        self.assertEqual(self.redeem(code, 100, "x" * 64)[0], 200)

    def test_requests_without_key_are_not_joined(self):
        code = self.card()
        for _ in range(3):
            self.assertEqual(self.redeem(code, 100)[::2], (200, None))
        self.assertEqual(self.balance(code), 4700)

    def test_kept_for_24_hours(self):
        code = self.card()
        self.redeem(code, 100, "k")
        self.at(NOON + DAY - 1)
        self.assertEqual(self.redeem(code, 100, "k")[2], "true")
        self.at(NOON + DAY + 1)
        self.assertEqual(self.send("GET", "/requests/k")[0], 404)
        self.assertEqual(self.redeem(code, 300, "k")[::2], (200, None))
        self.assertEqual(self.balance(code), 4600)
        self.at(NOON + DAY + 100)
        self.assertEqual(self.redeem(code, 300, "k")[::2], (200, "true"))

    def test_kept_over_a_restart(self):
        code = self.card()
        first = self.redeem(code, 100, "k")
        self.crash()
        self.start()
        self.assertEqual(self.redeem(code, 100, "k"), (200, first[1], "true"))
        self.assertEqual(self.balance(code), 4900)

    def test_retries_at_the_same_time(self):
        for number in range(4):
            code = self.card()
            with ThreadPoolExecutor(10) as pool:
                answers = list(pool.map(lambda _: self.redeem(code, 100, f"k{number}"), range(10)))
            self.assertEqual({(status, body["balance_cents"], body["entry"]) for status, body, _ in answers},
                             {(200, 4900, answers[0][1]["entry"])})
            self.assertEqual(sorted(str(replay) for _, _, replay in answers), ["None"] + ["true"] * 9)
            self.assertEqual(self.balance(code), 4900)

    def test_crash_halfway(self):
        for number in range(10):
            cards = [self.card(100000) for _ in range(6)]
            sent = [[] for _ in cards]
            busy = threading.Barrier(len(cards) + 1)

            def till(index):
                busy.wait()
                while True:
                    key = f"{number}-{index}-{len(sent[index])}"
                    sent[index].append(key)
                    try:
                        self.redeem(cards[index], 10, key)
                    except (OSError, HTTPException):
                        return

            threads = [threading.Thread(target=till, args=(index,)) for index in range(len(cards))]
            for thread in threads:
                thread.start()
            busy.wait()
            time.sleep(0.12 + number * 0.013)
            self.crash()
            for thread in threads:
                thread.join()
            self.start()
            for index, code in enumerate(cards):
                self.assertEqual(self.redeem(code, 10, sent[index][-1])[0], 200)
                self.assertEqual(self.balance(code), 100000 - 10 * len(sent[index]))

    def test_helpdesk_lookup(self):
        code = self.card(100)
        done = self.redeem(code, 60, "T7/2026-03-01#118+50%")
        self.redeem(code, 60, "refused?")
        self.redeem(code, 0, "invalid")
        self.assertEqual(self.send("GET", "/requests/" + quote("T7/2026-03-01#118+50%", safe=""))[:2],
                         (200, {"status": 200, "body": done[1]}))
        self.assertEqual(self.send("GET", "/requests/refused%3F")[:2],
                         (200, {"status": 409, "body": {"error": "insufficient_balance"}}))
        self.assertEqual(self.send("GET", "/requests/invalid")[:2], (404, {"error": "not_found"}))

    def test_helpdesk_sees_own_shop_only(self):
        code = self.card()
        self.redeem(code, 60, "k", "h")
        self.assertEqual(self.send("GET", "/requests/k", shop="m")[:2], (404, {"error": "not_found"}))
        self.assertEqual(self.send("GET", "/requests/k", shop="h")[0], 200)

    def test_one_entry_per_move(self):
        code = self.card()
        for _ in range(3):
            self.redeem(code, 100, "k", "m")
        entries = self.send("GET", f"/cards/{code}/entries")[1]["entries"]
        self.assertEqual([(entry["kind"], entry["shop"]) for entry in entries],
                         [("issue", "harbour"), ("redeem", "market")])
        self.assertEqual(self.send("GET", "/report?day=2026-03-01", shop="m")[1]["redeemed"], 100)
