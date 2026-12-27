import hashlib
import hmac
import json
import re
import secrets

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS walks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ads TEXT NOT NULL,
    used_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS cursor_secret (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    secret TEXT NOT NULL
);
"""
CURSOR_SECONDS = 3600


class BadCursor(Exception):
    pass


class CursorExpired(Exception):
    pass


class Walks:
    def __init__(self, ads):
        self.ads = ads
        ads.db.executescript(SCHEMA)
        with ads.db:
            ads.db.execute("INSERT OR IGNORE INTO cursor_secret VALUES (1, ?)", (secrets.token_hex(32),))
        self.secret = ads.db.execute("SELECT secret FROM cursor_secret").fetchone()[0].encode()

    def _sign(self, place, listing):
        return hmac.new(self.secret, json.dumps([place, listing], sort_keys=True).encode(), hashlib.sha256).hexdigest()

    def _cursor(self, walk, position, listing):
        place = f"{walk}-{position}-{clock.now()}"
        return f"{place}-{self._sign(place, listing)}"

    def _read(self, cursor, listing):
        if not re.fullmatch(r"[0-9]+-[0-9]+-[0-9]+-[0-9a-f]{64}", cursor):
            raise BadCursor
        place, _, signature = cursor.rpartition("-")
        if not hmac.compare_digest(signature, self._sign(place, listing)):
            raise BadCursor
        walk, position, given_at = map(int, place.split("-"))
        if clock.now() > given_at + CURSOR_SECONDS:
            raise CursorExpired
        return walk, position

    def page(self, listing, limit, cursor=None):
        now = clock.now()
        with self.ads.lock, self.ads.db as db:
            db.execute("DELETE FROM walks WHERE used_at < ?", (now - 2 * CURSOR_SECONDS,))
            if cursor is None:
                position = 0
                ids = [ad["id"] for ad in self.ads.live(**listing)]
                walk = None
            else:
                walk, position = self._read(cursor, listing)
                ids = json.loads(db.execute("SELECT ads FROM walks WHERE id = ?", (walk,)).fetchone()[0])
            live = {ad["id"]: ad for ad in self.ads.live()}
            items = []
            while position < len(ids) and len(items) < limit:
                if ids[position] in live:
                    items.append(live[ids[position]])
                position += 1
            if not any(ad_id in live for ad_id in ids[position:]):
                return items, None
            if walk is None:
                walk = db.execute("INSERT INTO walks (ads, used_at) VALUES (?, ?)", (json.dumps(ids), now)).lastrowid
            db.execute("UPDATE walks SET used_at = ? WHERE id = ?", (now, walk))
            return items, self._cursor(walk, position, listing)
