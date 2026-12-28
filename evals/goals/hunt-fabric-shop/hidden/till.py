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
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
OLD = """
CREATE TABLE fabrics (code TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE prices (id INTEGER PRIMARY KEY, fabric TEXT NOT NULL, day TEXT NOT NULL, cents INTEGER NOT NULL);
CREATE TABLE rolls (id INTEGER PRIMARY KEY, fabric TEXT NOT NULL, cm INTEGER NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, number TEXT NOT NULL, email TEXT, day TEXT NOT NULL, state TEXT NOT NULL, closed TEXT);
CREATE TABLE pieces (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, fabric TEXT NOT NULL, roll INTEGER NOT NULL, cm INTEGER NOT NULL, paid INTEGER);
"""


class Till(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "shop.db"
        self.env = {**os.environ, "SHOP_TODAY": str(self.folder / "today"), "PYTHONIOENCODING": "utf-8"}
        self.on("2026-12-03")
        self.url = None

    def on(self, day):
        (self.folder / "today.new").write_text(day)
        os.replace(self.folder / "today.new", self.folder / "today")

    def old(self, rolls=(), orders=(), prices=((1000, "2026-01-01"),)):
        db = sqlite3.connect(self.db)
        db.executescript(OLD)
        db.execute("INSERT INTO fabrics VALUES ('linen', 'Linen')")
        db.executemany("INSERT INTO prices (fabric, cents, day) VALUES ('linen', ?, ?)", prices)
        db.executemany("INSERT INTO rolls (fabric, cm) VALUES ('linen', ?)", [(cm,) for cm in rolls])
        for number, day, state, pieces in orders:
            sold = state == "sold"
            order = db.execute("INSERT INTO orders (number, email, day, state, closed) VALUES (?, ?, ?, ?, ?)",
                               (number, "ann@example.org", day, state, day if sold else None)).lastrowid
            for roll, cm, *paid in pieces:
                db.execute("INSERT INTO pieces (order_id, fabric, roll, cm, paid) VALUES (?, 'linen', ?, ?, ?)", (order, roll, cm, paid[0] if paid else None))
        db.commit()
        db.close()

    def shop(self, *metres, price="10.00"):
        self.run_cli("fabric", "linen", "Linen", price)
        for length in metres:
            self.run_cli("receive", "linen", str(length))

    def run_cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "shop", str(self.db), *args], cwd=PROJECT, env=self.env, capture_output=True, encoding="utf-8", timeout=60)
        if code is not None:
            self.assertEqual(run.returncode, code, f"{args}: {run.stdout[-300:]}{run.stderr[-500:]}")
        if code == 2:
            self.assertTrue(run.stderr.strip())
            self.assertNotIn("invalid choice", run.stderr)
            self.assertNotIn("Traceback", run.stderr)
        self.code = run.returncode
        return run.stdout.splitlines()

    def serve(self):
        server = subprocess.Popen([sys.executable, "-m", "shop", str(self.db), "serve", "--port", "0"], cwd=PROJECT, env=self.env,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8")
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)
        self.url = f"http://127.0.0.1:{re.search(r'[0-9]+', server.stdout.readline())[0]}"

    def call(self, method, path, body=None):
        if not self.url:
            self.serve()
        request = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"}, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                status, data = answer.status, answer.read()
        except urllib.error.HTTPError as answer:
            status, data = answer.code, answer.read()
            answer.close()
        return status, json.loads(data) if data else None

    def order(self, *metres):
        return self.call("POST", "/orders", {"email": "ann@example.org", "lines": [{"fabric": "linen", "metres": length} for length in metres]})

    def reserve(self, *metres):
        status, found = self.order(*metres)
        self.assertEqual(status, 201, found)
        return found["number"]

    def get(self, number):
        status, found = self.call("GET", f"/orders/{number}")
        self.assertEqual(status, 200, found)
        return found

    def change(self, number, line, metres):
        self.run_cli("change", number, str(line), str(metres), code=None)
        self.assertEqual(self.code, 0)
        return self.get(number)["total"]

    def refused(self, *args):
        self.run_cli(*args, code=None)
        self.assertNotEqual(self.code, 0, args)

    def longest(self):
        return self.call("GET", "/fabrics")[1][0]["longest"]

    def stock(self):
        rows = [re.fullmatch(r"(\d+)  \S+  (-?[\d.]+) m  free (-?[\d.]+) m", line) for line in self.run_cli("stock")]
        return {int(row[1]): (float(row[2]), float(row[3])) for row in rows}

    def open(self):
        return {line.split("  ")[0]: line.split("  ")[3] for line in self.run_cli("open")}

    def amount(self, *args):
        return self.run_cli(*args)[0].split(", ")[-1]

    def together(self, *calls):
        with ThreadPoolExecutor(len(calls)) as pool:
            return [run.result() for run in [pool.submit(call) for call in calls]]
