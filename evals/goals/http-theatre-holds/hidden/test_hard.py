import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
NOON = int(datetime(2026, 3, 1, 12, tzinfo=timezone.utc).timestamp())
CURTAIN = int(datetime(2026, 3, 1, 19, 30, tzinfo=timezone.utc).timestamp())
OLD_DATABASE = """
CREATE TABLE shows (id INTEGER PRIMARY KEY, title TEXT NOT NULL, starts_at INTEGER NOT NULL,
    capacity INTEGER NOT NULL, price_cents INTEGER NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, show_id INTEGER NOT NULL REFERENCES shows(id), email TEXT NOT NULL,
    quantity INTEGER NOT NULL, total_cents INTEGER NOT NULL, created_at INTEGER NOT NULL);
"""
NEVER_MORE = "'Whatever arrives at the same time, never sell or set aside more seats than there are'"


class HardHolds(unittest.TestCase):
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

    def launch(self):
        process = subprocess.Popen([sys.executable, "-m", "boxoffice", "--db", str(self.db), "--port", "0"],
                                   cwd=PROJECT, stdout=subprocess.PIPE, text=True,
                                   env={**os.environ, "BOXOFFICE_CLOCK": str(self.folder / "clock")})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return process

    def address(self, process):
        found = re.search(r"http://\S+", process.stdout.readline())
        self.assertTrue(found, "'two of these processes run [...] both on the same database file'")
        return found.group()

    def call(self, method, path, body=None, base=None):
        if not (base or self.base):
            self.base = self.address(self.launch())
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

    def take(self, kind, show, email="ann@x.test", quantity=1, base=None):
        status, body = self.call("POST", f"/shows/{show}/{kind}", {"email": email, "quantity": quantity}, base)
        return 201 if status == 200 else status, body

    def hold(self, *args, **more):
        status, hold = self.take("holds", *args, **more)
        self.assertEqual(status, 201, hold)
        return hold["id"]

    def old_database(self, *orders, capacity=20):
        db = sqlite3.connect(self.db)
        db.executescript(OLD_DATABASE)
        db.execute("INSERT INTO shows VALUES (1, 'Macbeth', ?, ?, 1000)", (CURTAIN, capacity))
        db.executemany("INSERT INTO orders (show_id, email, quantity, total_cents, created_at) VALUES (1, ?, ?, 0, 0)",
                       orders)
        db.commit()
        db.close()

    def test_hold_for_a_free_show_stays_free(self):
        show = self.new_show(price=0)
        hold = self.hold(show, quantity=2)
        self.call("PATCH", f"/shows/{show}", {"price_cents": 2500})
        self.assertEqual(self.call("POST", f"/holds/{hold}/confirm")[1]["total_cents"], 0,
                         "'People pay the price that applied when they took the hold'")

    def test_old_address_in_capitals(self):
        self.old_database((" ZO\u00cb@X.test ", 5))
        self.assertEqual(self.take("holds", 1, "zo\u00eb@x.test", 2), (409, {"error": "limit_reached"}),
                         "'Upper and lower case and spaces around an address make no difference' and 'Their email is stored "
                         "the way the buyer typed it'")
        self.assertEqual(self.take("holds", 1, "zo\u00eb@x.test", 1)[0], 201)

    def test_both_processes_start_together_on_the_old_database(self):
        self.old_database(("ann@x.test", 2), capacity=12)
        bases = [self.address(process) for process in [self.launch() for _ in range(2)]]
        with ThreadPoolExecutor(8) as pool:
            answers = list(pool.map(lambda n: self.take(("holds", "orders")[n % 2], 1, f"b{n}@x.test", 1, bases[n // 2 % 2])[0],
                                    range(20)))
        self.assertEqual((answers.count(201), answers.count(409)), (10, 10), NEVER_MORE)

    def test_one_process_restarts_while_the_other_sells(self):
        first = self.launch()
        self.base = self.address(first)
        other = self.address(self.launch())
        show = self.new_show(capacity=4)
        hold, released = self.hold(show, quantity=2), self.hold(show, "bob@x.test", 1)
        first.kill()
        first.wait()
        self.assertEqual(self.take("orders", show, "cas@x.test", 2, other), (409, {"error": "sold_out"}), NEVER_MORE)
        self.assertEqual(self.call("DELETE", f"/holds/{released}", base=other)[0], 204)
        self.assertIn(self.call("POST", f"/holds/{hold}/confirm", base=other)[0], (200, 201),
                         "'one can be restarted while the other keeps selling'")
        self.base = self.address(self.launch())
        self.assertEqual(self.call("POST", f"/holds/{hold}/confirm")[0], 200, "'confirming again answers 200'")

    def test_confirm_and_delete_at_the_same_moment(self):
        self.base = self.address(self.launch())
        other = self.address(self.launch())
        show = self.new_show(capacity=100)
        kept = 0
        for number in range(12):
            hold = self.hold(show, f"b{number}@x.test", 2)
            with ThreadPoolExecutor(2) as pool:
                confirm = pool.submit(self.call, "POST", f"/holds/{hold}/confirm")
                delete = pool.submit(self.call, "DELETE", f"/holds/{hold}", None, other)
            outcome = max(confirm.result()[0], 201), delete.result()[0]
            self.assertIn(outcome, ((201, 409), (404, 204)),
                          "'After that the hold is unknown' and 'A confirmed hold can't be deleted'")
            kept += 2 * (outcome[0] == 201)
        after = self.call("GET", f"/shows/{show}")[1]
        self.assertEqual((after["sold"], after["available"]), (kept, 100 - kept))

    def test_refused_change_of_a_show_changes_nothing(self):
        show = self.new_show()
        self.hold(show, quantity=5)
        self.assertEqual(self.call("PATCH", f"/shows/{show}", {"price_cents": 9900, "capacity": 4})[0], 409,
                         "'Capacity can't drop below the seats that are taken'")
        after = self.call("GET", f"/shows/{show}")[1]
        self.assertEqual((after["price_cents"], after["capacity"]), (1500, 20), "a refused call must not change the price")

    def test_numbers_add_up_during_the_rush(self):
        show = self.new_show(capacity=30)
        done, wrong = threading.Event(), []

        def look():
            while not done.is_set():
                for body in (self.call("GET", f"/shows/{show}")[1], self.call("GET", "/shows")[1]["shows"][0]):
                    held = body.get("held", 30 - body["sold"] - body["available"])
                    if body["sold"] + held + body["available"] != 30 or min(held, body["available"]) < 0:
                        wrong.append(body)

        def buy(number):
            status, hold = self.take("holds", show, f"b{number}@x.test", 1 + number % 3)
            if status == 201:
                self.call(*(("DELETE", f"/holds/{hold['id']}") if number % 4 == 0 else
                            ("POST", f"/holds/{hold['id']}/confirm")))

        looking = threading.Thread(target=look)
        looking.start()
        try:
            with ThreadPoolExecutor(8) as pool:
                list(pool.map(buy, range(50)))
        finally:
            done.set()
            looking.join()
        self.assertEqual(wrong, [], "'Shows get a `held` number next to `sold` and `available`'")
