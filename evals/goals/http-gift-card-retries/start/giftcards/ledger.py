import secrets
import sqlite3
import threading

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
"""
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class UnknownCard(Exception):
    pass


class InsufficientBalance(Exception):
    pass


class Ledger:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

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
        with self.lock, self.db:
            self.db.execute("INSERT INTO cards VALUES (?, 0)", (code,))
            self._move(shop, code, "issue", amount)
            return self._card(code)

    def topup(self, shop, code, amount):
        with self.lock, self.db:
            return self._move(shop, code, "topup", amount)

    def redeem(self, shop, code, amount):
        with self.lock, self.db:
            return self._move(shop, code, "redeem", -amount)

    def transfer(self, shop, source, target, amount):
        with self.lock, self.db:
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
