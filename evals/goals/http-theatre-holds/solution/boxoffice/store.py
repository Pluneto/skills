import math
import sqlite3
from contextlib import contextmanager

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS shows (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    capacity INTEGER NOT NULL,
    price_cents INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    show_id INTEGER NOT NULL REFERENCES shows(id),
    email TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    total_cents INTEGER NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS holds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    show_id INTEGER NOT NULL REFERENCES shows(id),
    email TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    price_cents INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    order_id INTEGER REFERENCES orders(id)
);
CREATE INDEX IF NOT EXISTS holds_by_show ON holds (show_id, expires_at);
"""
HOLD_SECONDS = 600
SEATS_PER_BUYER = 6
PAID = "COALESCE(status, 'paid') = 'paid'"
LIVE = "order_id IS NULL AND expires_at > ?"


class Refused(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


class Store:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in db.execute("PRAGMA table_info(orders)")}
            if "status" not in columns:
                db.execute("ALTER TABLE orders ADD COLUMN status TEXT")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @contextmanager
    def change(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def add_show(self, title, starts_at, capacity, price_cents):
        with self.connect() as db:
            cursor = db.execute("INSERT INTO shows (title, starts_at, capacity, price_cents) VALUES (?, ?, ?, ?)",
                                (title, starts_at, capacity, price_cents))
        return self.show(cursor.lastrowid)

    def _show(self, db, show_id):
        row = db.execute("SELECT * FROM shows WHERE id = ?", (show_id,)).fetchone()
        if row is None:
            raise Refused(404, "not_found")
        show = dict(row)
        show["sold"] = db.execute(f"SELECT COALESCE(SUM(quantity), 0) FROM orders WHERE show_id = ? AND {PAID}",
                                  (show_id,)).fetchone()[0]
        show["held"] = db.execute(f"SELECT COALESCE(SUM(quantity), 0) FROM holds WHERE show_id = ? AND {LIVE}",
                                  (show_id, clock.now())).fetchone()[0]
        show["available"] = show["capacity"] - show["sold"] - show["held"]
        return show

    def show(self, show_id):
        with self.connect() as db:
            db.execute("BEGIN")
            return self._show(db, show_id)

    def shows(self):
        with self.connect() as db:
            db.execute("BEGIN")
            ids = [row["id"] for row in db.execute("SELECT id FROM shows ORDER BY starts_at, id")]
            return [self._show(db, show_id) for show_id in ids]

    def change_show(self, show_id, capacity=None, price_cents=None):
        with self.change() as db:
            show = self._show(db, show_id)
            if capacity is not None:
                if capacity < show["sold"] + show["held"]:
                    raise Refused(409, "capacity_too_low")
                db.execute("UPDATE shows SET capacity = ? WHERE id = ?", (capacity, show_id))
            if price_cents is not None:
                db.execute("UPDATE shows SET price_cents = ? WHERE id = ?", (price_cents, show_id))
            return self._show(db, show_id)

    def _order(self, db, order_id):
        row = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            raise Refused(404, "not_found")
        order = dict(row)
        order["status"] = order["status"] or "paid"
        return order

    def order(self, order_id):
        with self.connect() as db:
            return self._order(db, order_id)

    def _seats_of(self, db, show_id, email):
        orders = db.execute(f"SELECT email, quantity FROM orders WHERE show_id = ? AND {PAID}", (show_id,))
        holds = db.execute(f"SELECT email, quantity FROM holds WHERE show_id = ? AND {LIVE}", (show_id, clock.now()))
        return sum(row["quantity"] for rows in (orders, holds) for row in rows
                   if row["email"].strip().lower() == email)

    def _check_sale(self, db, show_id, email, quantity):
        show = self._show(db, show_id)
        if clock.now() >= show["starts_at"]:
            raise Refused(409, "sales_closed")
        if self._seats_of(db, show_id, email) + quantity > SEATS_PER_BUYER:
            raise Refused(409, "limit_reached")
        if show["available"] < quantity:
            raise Refused(409, "sold_out")
        return show

    def _insert_order(self, db, show_id, email, quantity, price_cents):
        cursor = db.execute("INSERT INTO orders (show_id, email, quantity, total_cents, created_at, status) "
                            "VALUES (?, ?, ?, ?, ?, 'paid')",
                            (show_id, email, quantity, quantity * price_cents, int(clock.now())))
        return self._order(db, cursor.lastrowid)

    def add_order(self, show_id, email, quantity):
        with self.change() as db:
            show = self._check_sale(db, show_id, email, quantity)
            return self._insert_order(db, show_id, email, quantity, show["price_cents"])

    def cancel_order(self, order_id):
        with self.change() as db:
            self._order(db, order_id)
            db.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
            return self._order(db, order_id)

    def _hold(self, db, hold_id):
        row = db.execute("SELECT * FROM holds WHERE id = ?", (hold_id,)).fetchone()
        if row is None:
            raise Refused(404, "not_found")
        return row

    def add_hold(self, show_id, email, quantity):
        with self.change() as db:
            show = self._check_sale(db, show_id, email, quantity)
            cursor = db.execute("INSERT INTO holds (show_id, email, quantity, price_cents, expires_at) "
                                "VALUES (?, ?, ?, ?, ?)",
                                (show_id, email, quantity, show["price_cents"], math.ceil(clock.now()) + HOLD_SECONDS))
            return dict(self._hold(db, cursor.lastrowid))

    def confirm_hold(self, hold_id):
        with self.change() as db:
            hold = self._hold(db, hold_id)
            if hold["order_id"] is not None:
                return False, self._order(db, hold["order_id"])
            if clock.now() >= hold["expires_at"]:
                raise Refused(410, "hold_expired")
            if clock.now() >= self._show(db, hold["show_id"])["starts_at"]:
                raise Refused(409, "sales_closed")
            order = self._insert_order(db, hold["show_id"], hold["email"], hold["quantity"], hold["price_cents"])
            db.execute("UPDATE holds SET order_id = ? WHERE id = ?", (order["id"], hold_id))
            return True, order

    def release_hold(self, hold_id):
        with self.change() as db:
            if self._hold(db, hold_id)["order_id"] is not None:
                raise Refused(409, "already_confirmed")
            db.execute("DELETE FROM holds WHERE id = ?", (hold_id,))

    def doorlist(self, show_id):
        with self.connect() as db:
            self._show(db, show_id)
            seats = {}
            for row in db.execute(f"SELECT email, quantity FROM orders WHERE show_id = ? AND {PAID}", (show_id,)):
                email = row["email"].strip().lower()
                seats[email] = seats.get(email, 0) + row["quantity"]
        return [{"email": email, "seats": count} for email, count in sorted(seats.items())]
