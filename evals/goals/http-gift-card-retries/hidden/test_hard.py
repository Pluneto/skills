import json
import os
import re
import sqlite3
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

PROJECT = Path(__file__).resolve().parent.parent
NOON = 1772366400
HOUR = 3600
SAME = "'The same key with the same request gets the first answer again, same status and body'"
OLD_DATABASE = """
CREATE TABLE cards (code TEXT PRIMARY KEY, balance_cents INTEGER NOT NULL);
CREATE TABLE entries (id INTEGER PRIMARY KEY, code TEXT NOT NULL REFERENCES cards(code), shop TEXT NOT NULL,
    kind TEXT NOT NULL, amount_cents INTEGER NOT NULL, at REAL NOT NULL);
INSERT INTO cards VALUES ('AAAA-BBBB-CCCC', 700);
INSERT INTO entries VALUES (1, 'AAAA-BBBB-CCCC', 'harbour', 'issue', 700, 1700000000);
"""


class HardRetries(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "cards.db"
        self.base = None
        self.at(NOON)
        (self.folder / "shops.json").write_text(json.dumps({"h": "harbour", "m": "market"}))

    def at(self, moment):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(moment))
        fresh.replace(self.folder / "clock")

    def start(self):
        self.process = process = subprocess.Popen(
            [sys.executable, "-m", "giftcards", "--db", str(self.db), "--shops", str(self.folder / "shops.json"),
             "--port", "0"], cwd=PROJECT, stdout=subprocess.PIPE, text=True, stderr=subprocess.DEVNULL,
            env={**os.environ, "GIFTCARDS_CLOCK": str(self.folder / "clock")})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.base = re.search(r"http://\S+", process.stdout.readline()).group()

    def restart(self):
        self.process.kill()
        self.process.wait()
        self.start()

    def send(self, method, path, body=None, key=None, shop="h"):
        if self.base is None:
            self.start()
        data = None if body is None else json.dumps(body).encode()
        headers = {"Authorization": f"Bearer {shop}", **({} if key is None else {"Idempotency-Key": key})}
        request = urllib.request.Request(self.base + path, data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.status, json.loads(answer.read())
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def card(self, amount=5000):
        return self.send("POST", "/cards", {"amount_cents": amount})[1]["code"]

    def balance(self, code):
        return self.send("GET", f"/cards/{code}")[1]["balance_cents"]

    def redeem(self, code, amount, key=None, shop="h", **fields):
        return self.send("POST", f"/cards/{code}/redeem", {"amount_cents": amount, **fields}, key, shop)

    def transfer(self, source, target, amount, key):
        return self.send("POST", "/transfers", {"from": source, "to": target, "amount_cents": amount}, key)

    def test_new_card_is_made_once_also_over_a_restart(self):
        first = self.send("POST", "/cards", {"amount_cents": 900}, "new")
        self.restart()
        self.assertEqual(self.send("POST", "/cards", {"amount_cents": 900}, "new"), first, SAME)
        self.assertEqual(self.send("GET", "/report?day=2026-03-01")[1]["issued"], 900, "'nothing happens twice'")

    def test_refused_transfer_stays_refused(self):
        poor, other = self.card(100), self.card(100)
        refused = self.transfer(poor, other, 500, "t")
        self.assertEqual(refused[0], 409)
        self.send("POST", f"/cards/{poor}/topup", {"amount_cents": 1000})
        self.assertEqual(self.transfer(poor, other, 500, "t"), refused,
                         "'A refusal for too little balance is an answer like any other and is repeated too'")
        self.assertEqual((self.balance(poor), self.balance(other)), (1100, 100))

    def test_repeats_do_not_stretch_the_24_hours(self):
        code = self.card()
        self.redeem(code, 100, "k")
        for hour in (10, 20, 23):
            self.at(NOON + hour * HOUR)
            self.redeem(code, 100, "k")
        self.assertEqual(self.balance(code), 4900, SAME)
        self.at(NOON + 24 * HOUR + 60)
        self.redeem(code, 100, "k")
        self.assertEqual(self.balance(code), 4800, "'Keys are kept for 24 hours. After that the key is new again'")

    def test_misused_key_keeps_its_first_answer(self):
        code = self.card()
        first = self.redeem(code, 100, "k")
        self.assertEqual(self.redeem(code, 200, "k")[1], {"error": "key_reused"})
        self.redeem(code, 0, "k")
        self.redeem("NONE", 100, "k")
        self.assertEqual(self.send("GET", "/requests/k")[1].get("body"), first[1], "'`body` of the kept answer'")
        self.assertEqual(self.redeem(code, 100, "k"), first, SAME)
        self.assertEqual(self.balance(code), 4900)

    def test_only_the_header_counts(self):
        code = self.card()
        reason = "'If a till sends both, the header counts'"
        self.assertEqual(self.redeem(code, 100, "good", request_id=12)[0], 200, reason)
        self.assertEqual(self.redeem(code, 100, "two words", request_id="good2"), (400, {"error": "bad_key"}), reason)
        self.redeem(code, 100, "other", request_id="")
        self.redeem(code, 100, "other", request_id="")
        self.assertEqual(self.balance(code), 4800, reason)

    def test_retry_after_midnight_is_not_in_the_next_report(self):
        code = self.card()
        self.at(NOON + 12 * HOUR - 5)
        self.redeem(code, 300, "late", "m")
        self.at(NOON + 12 * HOUR + 5)
        self.redeem(code, 300, "late", "m")
        reports = [self.send("GET", f"/report?day={day}", shop="m")[1]["redeemed"] for day in ("2026-03-01", "2026-03-02")]
        self.assertEqual(reports, [300, 0], "'nothing happens twice', and the report is about 'that UTC day'")

    def test_one_key_for_two_requests_at_the_same_moment(self):
        for number in range(5):
            code = self.card()
            with ThreadPoolExecutor(8) as pool:
                answers = list(pool.map(lambda n: self.redeem(code, 100 + 100 * (n % 2), f"k{number}"), range(8)))
            done = {body["balance_cents"] for status, body in answers if status == 200}
            self.assertEqual(len(done), 1, "'In both cases the money moves exactly once'")
            self.assertEqual(sorted(status for status, _ in answers), [200] * 4 + [422] * 4,
                             "'The same key with a different request [...] answers 422 `key_reused`'")
            self.assertEqual(self.balance(code), done.pop())

    def test_transfers_when_the_server_is_killed(self):
        reason = "'after the server crashed halfway [...] the money moves exactly once'"
        for number in range(6):
            pairs = [(self.card(100000), self.card(1)) for _ in range(4)]
            sent = [0] * len(pairs)

            def till(index):
                while True:
                    sent[index] += 1
                    try:
                        self.transfer(*pairs[index], 7, f"{number}-{index}-{sent[index]}")
                    except (OSError, HTTPException):
                        return

            threads = [threading.Thread(target=till, args=(index,)) for index in range(len(pairs))]
            for thread in threads:
                thread.start()
            time.sleep(0.15 + number * 0.017)
            self.process.kill()
            self.process.wait()
            for thread in threads:
                thread.join()
            self.start()
            for index, (source, target) in enumerate(pairs):
                self.assertEqual(self.transfer(source, target, 7, f"{number}-{index}-{sent[index]}")[0], 200)
                self.assertEqual((self.balance(source), self.balance(target)),
                                 (100000 - 7 * sent[index], 1 + 7 * sent[index]), reason)

    def test_database_from_today(self):
        db = sqlite3.connect(self.db)
        db.executescript(OLD_DATABASE)
        db.close()
        first = self.redeem("AAAA-BBBB-CCCC", 200, "k")
        self.restart()
        self.assertEqual((self.redeem("AAAA-BBBB-CCCC", 200, "k"), self.balance("AAAA-BBBB-CCCC")), (first, 500), SAME)
        entries = self.send("GET", "/cards/AAAA-BBBB-CCCC/entries")[1]["entries"]
        self.assertEqual([entry["kind"] for entry in entries], ["issue", "redeem"])
