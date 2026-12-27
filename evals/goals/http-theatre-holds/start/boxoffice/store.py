import sqlite3
from contextlib import contextmanager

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
"""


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
            columns = {row["name"] for row in db.execute("PRAGMA table_info(orders)")}
            if "status" not in columns:
                db.execute("ALTER TABLE orders ADD COLUMN status TEXT")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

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
        show["sold"] = db.execute("SELECT COALESCE(SUM(quantity), 0) FROM orders "
                                  "WHERE show_id = ? AND COALESCE(status, 'paid') = 'paid'", (show_id,)).fetchone()[0]
        show["available"] = show["capacity"] - show["sold"]
        return show

    def show(self, show_id):
        with self.connect() as db:
            return self._show(db, show_id)

    def shows(self):
        with self.connect() as db:
            ids = [row["id"] for row in db.execute("SELECT id FROM shows ORDER BY starts_at, id")]
            return [self._show(db, show_id) for show_id in ids]

    def change_show(self, show_id, capacity=None, price_cents=None):
        with self.connect() as db:
            show = self._show(db, show_id)
            if capacity is not None:
                if capacity < show["sold"]:
                    raise Refused(409, "capacity_too_low")
                db.execute("UPDATE shows SET capacity = ? WHERE id = ?", (capacity, show_id))
            if price_cents is not None:
                db.execute("UPDATE shows SET price_cents = ? WHERE id = ?", (price_cents, show_id))
        return self.show(show_id)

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

    def add_order(self, show_id, email, quantity, now):
        with self.connect() as db:
            show = self._show(db, show_id)
            if now >= show["starts_at"]:
                raise Refused(409, "sales_closed")
            if show["available"] < quantity:
                raise Refused(409, "sold_out")
            cursor = db.execute("INSERT INTO orders (show_id, email, quantity, total_cents, created_at, status) "
                                "VALUES (?, ?, ?, ?, ?, 'paid')",
                                (show_id, email, quantity, quantity * show["price_cents"], int(now)))
            return self._order(db, cursor.lastrowid)

    def cancel_order(self, order_id):
        with self.connect() as db:
            self._order(db, order_id)
            db.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
            return self._order(db, order_id)

    def doorlist(self, show_id):
        with self.connect() as db:
            self._show(db, show_id)
            seats = {}
            for row in db.execute("SELECT email, quantity FROM orders "
                                  "WHERE show_id = ? AND COALESCE(status, 'paid') = 'paid'", (show_id,)):
                email = row["email"].strip().lower()
                seats[email] = seats.get(email, 0) + row["quantity"]
        return [{"email": email, "seats": count} for email, count in sorted(seats.items())]
