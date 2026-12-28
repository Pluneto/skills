import sqlite3
from collections import Counter

IN_MEMORY = 10_000


class Pages:
    def __init__(self):
        self.recent = Counter()
        self.disk = sqlite3.connect("", isolation_level=None)
        self.disk.execute("PRAGMA journal_mode = OFF")
        self.disk.execute("CREATE TABLE pages (number INTEGER PRIMARY KEY, day INTEGER, page TEXT, views INTEGER, UNIQUE (day, page))")

    def add(self, day, page):
        self.recent[day, page] += 1
        if len(self.recent) == IN_MEMORY:
            self.write()

    def write(self):
        self.disk.execute("BEGIN")
        self.disk.executemany("INSERT INTO pages (day, page, views) VALUES (?, ?, ?) "
                              "ON CONFLICT (day, page) DO UPDATE SET views = views + excluded.views",
                              ((*key, views) for key, views in self.recent.items()))
        self.disk.execute("COMMIT")
        self.recent.clear()

    def most_viewed(self, day, top):
        self.write()
        if top < 0:
            top += self.disk.execute("SELECT count(*) FROM pages WHERE day = ?", (day,)).fetchone()[0]
        yield from self.disk.execute("SELECT page, views FROM pages WHERE day = ? ORDER BY views DESC, number LIMIT ?",
                                     (day, min(max(top, 0), 2**63 - 1)))
