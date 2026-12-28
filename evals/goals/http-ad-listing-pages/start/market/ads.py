import sqlite3
import threading

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS ads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seller TEXT NOT NULL,
    title TEXT NOT NULL,
    text TEXT NOT NULL,
    category TEXT NOT NULL,
    price_cents INTEGER NOT NULL,
    bumped_at INTEGER NOT NULL,
    withdrawn INTEGER NOT NULL DEFAULT 0
);
"""
LIVE_SECONDS = 30 * 24 * 3600
ORDER = {"newest": "bumped_at DESC, id DESC", "cheapest": "price_cents, id DESC"}
FIELDS = ("id", "seller", "title", "text", "category", "price_cents", "bumped_at")


class Ads:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def _view(self, row):
        return {field: row[field] for field in FIELDS}

    def _is_live(self, row):
        return not row["withdrawn"] and clock.now() < row["bumped_at"] + LIVE_SECONDS

    def add(self, ad):
        with self.lock, self.db:
            cursor = self.db.execute("INSERT INTO ads (seller, title, text, category, price_cents, bumped_at) "
                                     "VALUES (:seller, :title, :text, :category, :price_cents, :now)",
                                     {**ad, "now": clock.now()})
            return self.get(cursor.lastrowid)

    def get(self, ad_id):
        with self.lock:
            row = self.db.execute("SELECT * FROM ads WHERE id = ?", (ad_id,)).fetchone()
        return self._view(row) if row and not row["withdrawn"] else None

    def change(self, ad_id, changes):
        with self.lock, self.db:
            ad = self.get(ad_id)
            if ad:
                self.db.execute("UPDATE ads SET title = :title, text = :text, category = :category, "
                                "price_cents = :price_cents, bumped_at = :bumped_at WHERE id = :id", {**ad, **changes})
            return ad and self.get(ad_id)

    def bump(self, ad_id):
        return self.change(ad_id, {"bumped_at": clock.now()})

    def withdraw(self, ad_id):
        with self.lock, self.db:
            found = self.get(ad_id) is not None
            self.db.execute("UPDATE ads SET withdrawn = 1 WHERE id = ?", (ad_id,))
            return found

    def live(self, seller=None, category=None, q=None, sort="newest"):
        with self.lock:
            rows = self.db.execute(f"SELECT * FROM ads ORDER BY {ORDER[sort]}").fetchall()
        words = (q or "").casefold()
        return [self._view(row) for row in rows
                if self._is_live(row)
                and (seller is None or row["seller"] == seller)
                and (category is None or row["category"] == category)
                and (words in row["title"].casefold() or words in row["text"].casefold())]
