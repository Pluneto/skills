import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS notebooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    owner TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    notebook_id INTEGER NOT NULL REFERENCES notebooks(id),
    author TEXT,
    title TEXT NOT NULL,
    text TEXT NOT NULL,
    draft INTEGER NOT NULL DEFAULT 0,
    changed INTEGER NOT NULL DEFAULT 0
);
"""


class Refused(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


NOT_FOUND = (404, "not_found")


class Notes:
    def __init__(self, path, max_pages):
        self.max_pages = max_pages
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def _notebook(self, user, notebook_id):
        row = self.db.execute("SELECT * FROM notebooks WHERE id = ? AND owner = ?", (notebook_id, user)).fetchone()
        if row is None:
            raise Refused(*NOT_FOUND)
        return self._with_count(row)

    def _with_count(self, row):
        count = self.db.execute("SELECT COUNT(*) FROM pages WHERE notebook_id = ?", (row["id"],)).fetchone()[0]
        return {**row, "page_count": count}

    def _page(self, user, page_id):
        row = self.db.execute("SELECT pages.*, owner FROM pages JOIN notebooks ON notebooks.id = notebook_id "
                              "WHERE pages.id = ? AND owner = ?", (page_id, user)).fetchone()
        if row is None:
            raise Refused(*NOT_FOUND)
        return self._page_view(row)

    def _page_view(self, row):
        return {"id": row["id"], "notebook_id": row["notebook_id"], "author": row["author"] or row["owner"],
                "title": row["title"], "text": row["text"], "draft": bool(row["draft"])}

    def _next_change(self):
        return self.db.execute("SELECT COALESCE(MAX(changed), 0) + 1 FROM pages").fetchone()[0]

    def notebooks(self, user):
        with self.lock:
            rows = self.db.execute("SELECT * FROM notebooks WHERE owner = ? ORDER BY name, id", (user,)).fetchall()
            return [self._with_count(row) for row in rows]

    def notebook(self, user, notebook_id):
        with self.lock:
            return self._notebook(user, notebook_id)

    def add_notebook(self, user, name):
        with self.lock, self.db:
            cursor = self.db.execute("INSERT INTO notebooks (name, owner) VALUES (?, ?)", (name, user))
            return self._notebook(user, cursor.lastrowid)

    def rename_notebook(self, user, notebook_id, name):
        with self.lock, self.db:
            self._notebook(user, notebook_id)
            self.db.execute("UPDATE notebooks SET name = ? WHERE id = ?", (name, notebook_id))
            return self._notebook(user, notebook_id)

    def delete_notebook(self, user, notebook_id):
        with self.lock, self.db:
            self._notebook(user, notebook_id)
            self.db.execute("DELETE FROM pages WHERE notebook_id = ?", (notebook_id,))
            self.db.execute("DELETE FROM notebooks WHERE id = ?", (notebook_id,))

    def pages(self, user, notebook_id):
        with self.lock:
            self._notebook(user, notebook_id)
            rows = self.db.execute("SELECT pages.*, owner FROM pages JOIN notebooks ON notebooks.id = notebook_id "
                                   "WHERE notebook_id = ? ORDER BY pages.id", (notebook_id,))
            return [self._page_view(row) for row in rows]

    def page(self, user, page_id):
        with self.lock:
            return self._page(user, page_id)

    def _check_limit(self, user):
        count = self.db.execute("SELECT COUNT(*) FROM pages JOIN notebooks ON notebooks.id = notebook_id "
                                "WHERE owner = ?", (user,)).fetchone()[0]
        if count >= self.max_pages:
            raise Refused(409, "too_many_pages")

    def add_page(self, user, notebook_id, title, text, draft):
        with self.lock, self.db:
            self._notebook(user, notebook_id)
            self._check_limit(user)
            cursor = self.db.execute("INSERT INTO pages (notebook_id, author, title, text, draft, changed) "
                                     "VALUES (?, ?, ?, ?, ?, ?)",
                                     (notebook_id, user, title, text, draft, self._next_change()))
            return self._page(user, cursor.lastrowid)

    def change_page(self, user, page_id, changes):
        with self.lock, self.db:
            page = {**self._page(user, page_id), **changes}
            self._notebook(user, page["notebook_id"])
            self.db.execute("UPDATE pages SET notebook_id = ?, title = ?, text = ?, draft = ?, changed = ? WHERE id = ?",
                            (page["notebook_id"], page["title"], page["text"], page["draft"], self._next_change(),
                             page_id))
            return self._page(user, page_id)

    def delete_page(self, user, page_id):
        with self.lock, self.db:
            self._page(user, page_id)
            self.db.execute("DELETE FROM pages WHERE id = ?", (page_id,))

    def search(self, user, words):
        with self.lock:
            rows = self.db.execute("SELECT pages.*, owner FROM pages JOIN notebooks ON notebooks.id = notebook_id "
                                   "WHERE owner = ? ORDER BY pages.id", (user,)).fetchall()
        return [self._page_view(row) for row in rows
                if words.casefold() in row["title"].casefold() or words.casefold() in row["text"].casefold()]

    def recent(self, user):
        with self.lock:
            rows = self.db.execute("SELECT pages.*, owner FROM pages JOIN notebooks ON notebooks.id = notebook_id "
                                   "WHERE owner = ? ORDER BY changed DESC, pages.id DESC LIMIT 20", (user,)).fetchall()
        return [self._page_view(row) for row in rows]
