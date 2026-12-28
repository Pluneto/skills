import json
import secrets
import sqlite3
import threading
from contextlib import contextmanager

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS cards (
    code TEXT PRIMARY KEY,
    balance_cents INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL REFERENCES cards(code),
    shop TEXT NOT NULL,
    kind TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS kept_answers (
    shop TEXT NOT NULL,
    key TEXT NOT NULL,
    request TEXT NOT NULL,
    status INTEGER NOT NULL,
    body TEXT NOT NULL,
    at REAL NOT NULL,
    PRIMARY KEY (shop, key)
);
"""
KEEP_SECONDS = 24 * 3600
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class UnknownCard(Exception):
    pass


class InsufficientBalance(Exception):
    pass


class KeyReused(Exception):
    pass


class Ledger:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    @contextmanager
    def step(self):
        with self.lock:
            outer = not self.db.in_transaction
            self.db.execute("BEGIN IMMEDIATE" if outer else "SAVEPOINT step")
            try:
                yield
            except BaseException:
                self.db.execute("ROLLBACK" if outer else "ROLLBACK TO step")
                if not outer:
                    self.db.execute("RELEASE step")
                raise
            self.db.execute("COMMIT" if outer else "RELEASE step")

    def once(self, shop, key, request, action):
        with self.step():
            self.db.execute("DELETE FROM kept_answers WHERE at <= ?", (clock.now() - KEEP_SECONDS,))
            kept = self._kept(shop, key)
            if kept:
                if kept["request"] != request:
                    raise KeyReused(key)
                return kept["status"], json.loads(kept["body"]), True
            status, body = action()
            self.db.execute("INSERT INTO kept_answers VALUES (?, ?, ?, ?, ?, ?)",
                            (shop, key, request, status, json.dumps(body), clock.now()))
            return status, body, False

    def _kept(self, shop, key):
        return self.db.execute("SELECT request, status, body FROM kept_answers WHERE shop = ? AND key = ? AND at > ?",
                               (shop, key, clock.now() - KEEP_SECONDS)).fetchone()

    def kept_answer(self, shop, key):
        with self.lock:
            kept = self._kept(shop, key)
        return kept and {"status": kept["status"], "body": json.loads(kept["body"])}

    def _card(self, code):
        row = self.db.execute("SELECT code, balance_cents FROM cards WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise UnknownCard(code)
        return dict(row)

    def _move(self, shop, code, kind, amount):
        balance = self._card(code)["balance_cents"] + amount
        if balance < 0:
            raise InsufficientBalance(code)
        self.db.execute("UPDATE cards SET balance_cents = ? WHERE code = ?", (balance, code))
        cursor = self.db.execute("INSERT INTO entries (code, shop, kind, amount_cents, at) VALUES (?, ?, ?, ?, ?)",
                                 (code, shop, kind, abs(amount), clock.now()))
        return {"entry": cursor.lastrowid, "code": code, "balance_cents": balance}

    def card(self, code):
        with self.lock:
            return self._card(code)

    def issue(self, shop, amount):
        code = "-".join("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3))
        with self.step():
            self.db.execute("INSERT INTO cards VALUES (?, 0)", (code,))
            self._move(shop, code, "issue", amount)
            return self._card(code)

    def topup(self, shop, code, amount):
        with self.step():
            return self._move(shop, code, "topup", amount)

    def redeem(self, shop, code, amount):
        with self.step():
            return self._move(shop, code, "redeem", -amount)

    def transfer(self, shop, source, target, amount):
        with self.step():
            self._card(target)
            self._move(shop, source, "transfer_out", -amount)
            self._move(shop, target, "transfer_in", amount)
            return {"from": self._card(source), "to": self._card(target)}

    def entries(self, code):
        with self.lock:
            self._card(code)
            rows = self.db.execute("SELECT id AS entry, shop, kind, amount_cents, at FROM entries WHERE code = ? "
                                   "ORDER BY id", (code,)).fetchall()
        return [dict(row) for row in rows]

    def report(self, shop, day):
        sums = {"issue": 0, "topup": 0, "redeem": 0}
        with self.lock:
            for row in self.db.execute("SELECT kind, amount_cents, at FROM entries WHERE shop = ?", (shop,)):
                if row["kind"] in sums and clock.day_of(row["at"]) == day:
                    sums[row["kind"]] += row["amount_cents"]
        return {"day": day, "shop": shop, "issued": sums["issue"], "topped_up": sums["topup"],
                "redeemed": sums["redeem"]}
