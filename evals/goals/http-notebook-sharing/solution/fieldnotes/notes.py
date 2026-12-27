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
    changed INTEGER NOT NULL DEFAULT 0,
    placed INTEGER
);
CREATE TABLE IF NOT EXISTS members (
    notebook_id INTEGER NOT NULL REFERENCES notebooks(id),
    user TEXT NOT NULL,
    role TEXT NOT NULL,
    PRIMARY KEY (notebook_id, user)
);
"""
PLACE = "COALESCE(placed, pages.id)"
SEEN_NOTEBOOKS = """
SELECT notebooks.*, CASE WHEN owner = :user THEN 'owner' ELSE members.role END AS role
FROM notebooks LEFT JOIN members ON members.notebook_id = notebooks.id AND members.user = :user
WHERE (owner = :user OR members.role IS NOT NULL)
"""
SEEN_PAGES = f"""
SELECT pages.*, seen.owner, COALESCE(pages.author, seen.owner) AS writer
FROM pages JOIN ({SEEN_NOTEBOOKS}) AS seen ON seen.id = pages.notebook_id
WHERE (NOT pages.draft OR COALESCE(pages.author, seen.owner) = :user)
"""


class Refused(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


NOT_FOUND = (404, "not_found")
FORBIDDEN = (403, "forbidden")
WRITE = ("owner", "writer")


class Notes:
    def __init__(self, path, max_pages, users):
        self.users = users
        self.max_pages = max_pages
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        if "placed" not in {row["name"] for row in self.db.execute("PRAGMA table_info(pages)")}:
            self.db.execute("ALTER TABLE pages ADD COLUMN placed INTEGER")

    def close(self):
        self.db.close()

    def _notebook(self, user, notebook_id, *roles):
        row = self.db.execute(f"{SEEN_NOTEBOOKS} AND notebooks.id = :id", {"user": user, "id": notebook_id}).fetchone()
        if row is None:
            raise Refused(*NOT_FOUND)
        if roles and row["role"] not in roles:
            raise Refused(*FORBIDDEN)
        return self._with_count(user, row)

    def _with_count(self, user, row):
        count = self.db.execute(f"SELECT COUNT(*) FROM ({SEEN_PAGES} AND notebook_id = :id)",
                                {"user": user, "id": row["id"]}).fetchone()[0]
        return {**row, "page_count": count}

    def _page(self, user, page_id):
        row = self.db.execute(f"{SEEN_PAGES} AND pages.id = :id", {"user": user, "id": page_id}).fetchone()
        if row is None:
            raise Refused(*NOT_FOUND)
        return self._page_view(row)

    def _page_view(self, row):
        return {"id": row["id"], "notebook_id": row["notebook_id"], "author": row["writer"],
                "title": row["title"], "text": row["text"], "draft": bool(row["draft"])}

    def _next_place(self):
        return self.db.execute(f"SELECT COALESCE(MAX({PLACE}), 0) + 1 FROM pages").fetchone()[0]

    def _next_change(self):
        return self.db.execute("SELECT COALESCE(MAX(changed), 0) + 1 FROM pages").fetchone()[0]

    def notebooks(self, user):
        with self.lock:
            rows = self.db.execute(f"{SEEN_NOTEBOOKS} ORDER BY name, notebooks.id", {"user": user}).fetchall()
            return [self._with_count(user, row) for row in rows]

    def notebook(self, user, notebook_id):
        with self.lock:
            return self._notebook(user, notebook_id)

    def add_notebook(self, user, name):
        with self.lock, self.db:
            cursor = self.db.execute("INSERT INTO notebooks (name, owner) VALUES (?, ?)", (name, user))
            return self._notebook(user, cursor.lastrowid)

    def rename_notebook(self, user, notebook_id, name):
        with self.lock, self.db:
            self._notebook(user, notebook_id, "owner")
            self.db.execute("UPDATE notebooks SET name = ? WHERE id = ?", (name, notebook_id))
            return self._notebook(user, notebook_id)

    def delete_notebook(self, user, notebook_id):
        with self.lock, self.db:
            self._notebook(user, notebook_id, "owner")
            self.db.execute("DELETE FROM pages WHERE notebook_id = ?", (notebook_id,))
            self.db.execute("DELETE FROM members WHERE notebook_id = ?", (notebook_id,))
            self.db.execute("DELETE FROM notebooks WHERE id = ?", (notebook_id,))

    def pages(self, user, notebook_id):
        with self.lock:
            self._notebook(user, notebook_id)
            rows = self.db.execute(f"{SEEN_PAGES} AND notebook_id = :id ORDER BY {PLACE}, pages.id",
                                   {"user": user, "id": notebook_id})
            return [self._page_view(row) for row in rows]

    def page(self, user, page_id):
        with self.lock:
            return self._page(user, page_id)

    def _check_limit(self, owner):
        count = self.db.execute("SELECT COUNT(*) FROM pages JOIN notebooks ON notebooks.id = notebook_id "
                                "WHERE owner = ?", (owner,)).fetchone()[0]
        if count >= self.max_pages:
            raise Refused(409, "too_many_pages")

    def add_page(self, user, notebook_id, title, text, draft):
        with self.lock, self.db:
            self._check_limit(self._notebook(user, notebook_id, *WRITE)["owner"])
            cursor = self.db.execute("INSERT INTO pages (notebook_id, author, title, text, draft, changed, placed) "
                                     "VALUES (?, ?, ?, ?, ?, ?, ?)",
                                     (notebook_id, user, title, text, draft, self._next_change(), self._next_place()))
            return self._page(user, cursor.lastrowid)

    def change_page(self, user, page_id, changes):
        with self.lock, self.db:
            old = self._page(user, page_id)
            page = {**old, **changes}
            source = self._notebook(user, old["notebook_id"], *WRITE)
            target = self._notebook(user, page["notebook_id"], *WRITE)
            if page["draft"] and not old["draft"] and old["author"] != user:
                raise Refused(*FORBIDDEN)
            if target["owner"] != source["owner"]:
                self._check_limit(target["owner"])
            if target["id"] != source["id"]:
                self.db.execute("UPDATE pages SET placed = ? WHERE id = ?", (self._next_place(), page_id))
            self.db.execute("UPDATE pages SET notebook_id = ?, author = ?, title = ?, text = ?, draft = ?, changed = ? "
                            "WHERE id = ?", (page["notebook_id"], old["author"], page["title"], page["text"],
                                             page["draft"], self._next_change(), page_id))
            return self._page(user, page_id)

    def delete_page(self, user, page_id):
        with self.lock, self.db:
            self._notebook(user, self._page(user, page_id)["notebook_id"], *WRITE)
            self.db.execute("DELETE FROM pages WHERE id = ?", (page_id,))

    def search(self, user, words):
        with self.lock:
            rows = self.db.execute(f"{SEEN_PAGES} ORDER BY pages.id", {"user": user}).fetchall()
        return [self._page_view(row) for row in rows
                if words.casefold() in row["title"].casefold() or words.casefold() in row["text"].casefold()]

    def recent(self, user):
        with self.lock:
            rows = self.db.execute(f"{SEEN_PAGES} ORDER BY changed DESC, pages.id DESC LIMIT 20", {"user": user}).fetchall()
        return [self._page_view(row) for row in rows]

    def members(self, user, notebook_id):
        with self.lock:
            self._notebook(user, notebook_id)
            rows = self.db.execute("SELECT user, role FROM members WHERE notebook_id = ? ORDER BY user", (notebook_id,))
            return [dict(row) for row in rows]

    def set_member(self, user, notebook_id, member, role):
        with self.lock, self.db:
            if self._notebook(user, notebook_id, "owner")["owner"] == member:
                raise Refused(409, "is_owner")
            if member not in self.users:
                raise Refused(422, "unknown_user")
            self.db.execute("INSERT OR REPLACE INTO members VALUES (?, ?, ?)", (notebook_id, member, role))
        return {"user": member, "role": role}

    def remove_member(self, user, notebook_id, member):
        with self.lock, self.db:
            self._notebook(user, notebook_id, *(() if user == member else ("owner",)))
            gone = self.db.execute("DELETE FROM members WHERE notebook_id = ? AND user = ?", (notebook_id, member))
            if not gone.rowcount:
                raise Refused(*NOT_FOUND)
            self.db.execute("DELETE FROM pages WHERE notebook_id = ? AND author = ? AND draft", (notebook_id, member))
