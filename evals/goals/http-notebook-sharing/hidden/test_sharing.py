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
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
OLD_DATABASE = """
CREATE TABLE notebooks (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, owner TEXT NOT NULL);
CREATE TABLE pages (id INTEGER PRIMARY KEY AUTOINCREMENT, notebook_id INTEGER NOT NULL REFERENCES notebooks(id),
    author TEXT, title TEXT NOT NULL, text TEXT NOT NULL, draft INTEGER NOT NULL DEFAULT 0,
    changed INTEGER NOT NULL DEFAULT 0);
INSERT INTO notebooks VALUES (1, 'Old', 'ann');
INSERT INTO pages VALUES (1, 1, NULL, 'Old heron', 'grey', 0, 1);
INSERT INTO pages VALUES (2, 1, NULL, 'Old draft', 'heron idea', 1, 2);
"""
MISSING = (404, {"error": "not_found"})
FORBIDDEN = (403, {"error": "forbidden"})


class Sharing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.base = None

    def serve(self, max_pages=100):
        (self.folder / "users.json").write_text(json.dumps({f"t-{name}": name for name in ("ann", "bob", "cas")}))
        process = subprocess.Popen([sys.executable, "-m", "fieldnotes", "--db", str(self.folder / "notes.db"),
                                    "--users", str(self.folder / "users.json"), "--port", "0",
                                    "--max-pages", str(max_pages)], cwd=PROJECT, stdout=subprocess.PIPE, text=True,
                                   env=dict(os.environ))
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.base = re.search(r"http://\S+", process.stdout.readline()).group()

    def call(self, user, method, path, body=None):
        if not self.base:
            self.serve()
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, method=method,
                                         headers={"Authorization": f"Bearer t-{user}"})
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                raw = answer.read().decode()
                is_text = "markdown" in answer.headers.get("Content-Type", "")
                return answer.status, raw if is_text else json.loads(raw or "null")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read() or b"null")

    def notebook(self, user="ann", name="Birds", **members):
        status, notebook = self.call(user, "POST", "/notebooks", {"name": name})
        self.assertEqual(status, 201)
        for member, role in members.items():
            self.share(notebook["id"], member, role, user)
        return notebook["id"]

    def share(self, notebook, member, role, user="ann"):
        status, body = self.call(user, "PUT", f"/notebooks/{notebook}/members/{member}", {"role": role})
        self.assertIn(status, (200, 201, 204), body)

    def page(self, notebook, title="Heron", user="ann", **fields):
        status, page = self.call(user, "POST", f"/notebooks/{notebook}/pages", {"title": title, **fields})
        self.assertEqual(status, 201, page)
        return page["id"]

    def titles(self, user, path):
        status, body = self.call(user, "GET", path)
        self.assertEqual(status, 200)
        return [page["title"] for page in body["pages"]]

    def test_answer_to_sharing(self):
        notebook = self.notebook()
        for role in ("reader", "writer"):
            self.assertEqual(self.call("ann", "PUT", f"/notebooks/{notebook}/members/cas", {"role": role}),
                             (200, {"user": "cas", "role": role}))

    def test_members_list(self):
        notebook = self.notebook(cas="reader", bob="reader")
        self.share(notebook, "bob", "writer")
        expected = {"members": [{"user": "bob", "role": "writer"}, {"user": "cas", "role": "reader"}]}
        for user in ("ann", "bob", "cas"):
            self.assertEqual(self.call(user, "GET", f"/notebooks/{notebook}/members"), (200, expected))

    def test_member_input_errors(self):
        notebook = self.notebook()
        path = f"/notebooks/{notebook}/members"
        self.assertEqual(self.call("ann", "PUT", f"{path}/zed", {"role": "reader"}), (422, {"error": "unknown_user"}))
        for role in ("owner", "", None, ["reader"]):
            self.assertEqual(self.call("ann", "PUT", f"{path}/bob", {"role": role}), (422, {"error": "invalid_role"}))
        self.assertEqual(self.call("ann", "PUT", f"{path}/ann", {"role": "reader"}), (409, {"error": "is_owner"}))
        self.assertEqual(self.call("ann", "DELETE", f"{path}/bob"), MISSING)

    def test_reader_reads_everywhere(self):
        notebook = self.notebook(bob="reader")
        page = self.page(notebook, "Heron", text="grey")
        self.assertEqual(self.call("bob", "GET", f"/pages/{page}")[1]["author"], "ann")
        for path in (f"/notebooks/{notebook}/pages", "/search?q=HERON", "/recent"):
            self.assertEqual(self.titles("bob", path), ["Heron"], path)
        status, text = self.call("bob", "GET", f"/notebooks/{notebook}/export")
        self.assertEqual(status, 200)
        for part in ("Birds", "Heron", "grey"):
            self.assertIn(part, text)

    def test_role_in_every_notebook(self):
        shared = self.notebook(name="B", bob="reader", cas="writer")
        self.notebook("bob", "A")
        listed = self.call("bob", "GET", "/notebooks")[1]["notebooks"]
        self.assertEqual([(n["name"], n["owner"], n["role"]) for n in listed],
                         [("A", "bob", "owner"), ("B", "ann", "reader")])
        self.assertEqual(self.call("cas", "GET", f"/notebooks/{shared}")[1]["role"], "writer")
        self.assertEqual(self.call("ann", "PATCH", f"/notebooks/{shared}", {"name": "C"})[1]["role"], "owner")
        self.assertEqual(self.call("ann", "POST", "/notebooks", {"name": "D"})[1]["role"], "owner")

    def test_reader_changes_nothing(self):
        notebook = self.notebook(bob="reader")
        page = self.page(notebook)
        self.assertEqual(self.call("bob", "POST", f"/notebooks/{notebook}/pages", {"title": "x"}), FORBIDDEN)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}", {"title": "x"}), FORBIDDEN)
        self.assertEqual(self.call("bob", "DELETE", f"/pages/{page}"), FORBIDDEN)
        self.assertEqual(self.titles("ann", f"/notebooks/{notebook}/pages"), ["Heron"])

    def test_writer_works_on_pages(self):
        notebook = self.notebook(bob="writer")
        page = self.page(notebook)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}", {"title": "Swan", "draft": False})[1]["author"],
                         "ann")
        self.page(notebook, "Swift", "bob")
        self.assertEqual(self.titles("ann", f"/notebooks/{notebook}/pages"), ["Swan", "Swift"])
        self.assertEqual(self.call("bob", "DELETE", f"/pages/{page}")[0], 204)
        self.assertEqual(self.titles("ann", f"/notebooks/{notebook}/pages"), ["Swift"])

    def test_owner_only_actions(self):
        notebook = self.notebook(bob="writer", cas="reader")
        for user in ("bob", "cas"):
            self.assertEqual(self.call(user, "PATCH", f"/notebooks/{notebook}", {"name": "x"}), FORBIDDEN)
            self.assertEqual(self.call(user, "DELETE", f"/notebooks/{notebook}"), FORBIDDEN)
            self.assertEqual(self.call(user, "PUT", f"/notebooks/{notebook}/members/bob", {"role": "writer"}), FORBIDDEN)
        self.assertEqual(self.call("bob", "DELETE", f"/notebooks/{notebook}/members/cas"), FORBIDDEN)
        self.assertEqual(self.call("ann", "GET", f"/notebooks/{notebook}")[1]["name"], "Birds")

    def test_outsiders_find_nothing(self):
        notebook = self.notebook(bob="writer")
        page = self.page(notebook)
        for method, path, body in (("GET", f"/notebooks/{notebook}/members", None), ("GET", f"/pages/{page}", None),
                                   ("PUT", f"/notebooks/{notebook}/members/cas", {"role": "writer"}),
                                   ("DELETE", f"/notebooks/{notebook}/members/bob", None),
                                   ("DELETE", f"/notebooks/{notebook}/members/cas", None),
                                   ("DELETE", f"/notebooks/{notebook}", None),
                                   ("POST", f"/notebooks/{notebook}/pages", {"title": "x"}),
                                   ("PATCH", f"/pages/{page}", {"title": "x"})):
            self.assertEqual(self.call("cas", method, path, body), MISSING, (method, path))

    def test_draft_is_for_its_author(self):
        notebook = self.notebook(bob="writer", cas="writer")
        self.page(notebook, "Public")
        draft = self.page(notebook, "Secret", "bob", draft=True)
        for user in ("ann", "cas"):
            self.assertEqual(self.call(user, "GET", f"/pages/{draft}"), MISSING)
            self.assertEqual(self.call(user, "PATCH", f"/pages/{draft}", {"draft": False}), MISSING)
            self.assertEqual(self.call(user, "DELETE", f"/pages/{draft}"), MISSING)
            for path in (f"/notebooks/{notebook}/pages", "/recent"):
                self.assertEqual(self.titles(user, path), ["Public"])
            self.assertEqual(self.titles(user, "/search?q=secret"), [])
            self.assertNotIn("Secret", self.call(user, "GET", f"/notebooks/{notebook}/export")[1])
        self.assertEqual(self.titles("bob", "/search?q=secret"), ["Secret"])

    def test_page_count_leaves_out_drafts_of_others(self):
        notebook = self.notebook(bob="writer")
        self.page(notebook, "Public")
        self.page(notebook, "Secret", "bob", draft=True)
        counts = {user: self.call(user, "GET", f"/notebooks/{notebook}")[1]["page_count"] for user in ("ann", "bob")}
        self.assertEqual(counts, {"ann": 1, "bob": 2})
        self.assertEqual(self.call("ann", "GET", "/notebooks")[1]["notebooks"][0]["page_count"], 1)

    def test_recent_is_full_despite_drafts_of_others(self):
        notebook = self.notebook(bob="writer")
        for number in range(22):
            self.page(notebook, f"P{number}")
        for number in range(5):
            self.page(notebook, "Secret", "bob", draft=True)
        self.assertEqual(self.titles("ann", "/recent"), [f"P{number}" for number in range(21, 1, -1)])

    def test_only_author_makes_it_a_draft_again(self):
        notebook = self.notebook(bob="writer")
        page, own = self.page(notebook), self.page(notebook, "Swift", "bob")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}", {"draft": True}), FORBIDDEN)
        self.assertEqual(self.call("ann", "PATCH", f"/pages/{own}", {"draft": True}), FORBIDDEN)
        self.assertEqual(self.call("ann", "GET", f"/pages/{page}")[1]["draft"], False)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{own}", {"draft": True})[0], 200)
        self.assertEqual(self.titles("ann", f"/notebooks/{notebook}/pages"), ["Heron"])

    def test_limit_is_the_owners(self):
        self.serve(max_pages=3)
        shared, own = self.notebook(bob="writer"), self.notebook("bob")
        for number in range(3):
            self.page(own, f"B{number}", "bob")
        self.page(shared, "one", "bob")
        self.page(shared, "two", "bob", draft=True)
        self.page(shared, "three")
        for user in ("ann", "bob"):
            self.assertEqual(self.call(user, "POST", f"/notebooks/{shared}/pages", {"title": "x"}),
                             (409, {"error": "too_many_pages"}))

    def test_moving_needs_write_access_on_both_sides(self):
        shared, own, hidden = self.notebook(bob="reader"), self.notebook("bob"), self.notebook()
        theirs, mine = self.page(shared), self.page(own, "Swift", "bob")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{theirs}", {"notebook_id": own}), FORBIDDEN)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{mine}", {"notebook_id": shared}), FORBIDDEN)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{mine}", {"notebook_id": hidden}), MISSING)
        self.share(shared, "bob", "writer")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{mine}", {"notebook_id": shared})[0], 200)
        self.assertEqual(self.titles("ann", f"/notebooks/{shared}/pages"), ["Heron", "Swift"])

    def test_moving_respects_the_limit_of_the_new_owner(self):
        self.serve(max_pages=2)
        shared, other, own = self.notebook(bob="writer"), self.notebook(name="Trees"), self.notebook("bob")
        page = self.page(shared)
        self.page(shared, "Swan")
        mine = self.page(own, "Swift", "bob")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{mine}", {"notebook_id": shared}),
                         (409, {"error": "too_many_pages"}))
        self.assertEqual(self.call("ann", "PATCH", f"/pages/{page}", {"notebook_id": other})[0], 200)
        self.assertEqual(self.titles("bob", f"/notebooks/{own}/pages"), ["Swift"])

    def test_changes_are_visible_at_once(self):
        notebook = self.notebook()
        page = self.page(notebook)
        self.assertEqual(self.titles("bob", "/recent"), [])
        self.assertEqual(self.call("bob", "GET", f"/pages/{page}"), MISSING)
        self.share(notebook, "bob", "writer")
        self.assertEqual(self.titles("bob", "/recent"), ["Heron"])
        self.assertEqual(self.titles("ann", f"/notebooks/{notebook}/pages"), ["Heron"])
        self.call("bob", "PATCH", f"/pages/{page}", {"title": "Swan"})
        self.assertEqual(self.titles("ann", f"/notebooks/{notebook}/pages"), ["Swan"])
        self.call("ann", "DELETE", f"/notebooks/{notebook}/members/bob")
        self.assertEqual(self.titles("bob", "/recent"), [])
        self.assertEqual(self.call("bob", "GET", f"/pages/{page}"), MISSING)

    def test_leaving(self):
        notebook, other = self.notebook(bob="reader", cas="writer"), self.notebook(bob="writer")
        self.assertEqual(self.call("bob", "DELETE", f"/notebooks/{notebook}/members/bob"), (204, None))
        self.assertEqual(self.call("bob", "GET", f"/notebooks/{notebook}"), MISSING)
        self.assertEqual(self.call("bob", "GET", f"/notebooks/{other}")[0], 200)
        self.assertEqual(self.call("cas", "GET", f"/notebooks/{notebook}/members")[1],
                         {"members": [{"user": "cas", "role": "writer"}]})

    def test_pages_stay_and_drafts_go(self):
        self.serve(max_pages=3)
        notebook, other = self.notebook(bob="writer"), self.notebook("bob")
        page = self.page(notebook, "Swift", "bob")
        draft = self.page(notebook, "Secret", "bob", draft=True)
        own = self.page(notebook, "Idea", "ann", draft=True)
        elsewhere = self.page(other, "Kept", "bob", draft=True)
        self.call("ann", "DELETE", f"/notebooks/{notebook}/members/bob")
        self.assertEqual(self.call("ann", "GET", f"/pages/{page}")[1]["author"], "bob")
        self.assertEqual(self.call("ann", "GET", f"/pages/{own}")[0], 200)
        self.assertEqual(self.call("bob", "GET", f"/pages/{elsewhere}")[0], 200)
        self.page(notebook, "Room again")
        self.share(notebook, "bob", "writer")
        self.assertEqual(self.call("bob", "GET", f"/pages/{draft}"), MISSING)

    def old_database(self):
        db = sqlite3.connect(self.folder / "notes.db")
        db.executescript(OLD_DATABASE)
        db.close()

    def test_old_pages_belong_to_the_owner(self):
        self.old_database()
        self.share(1, "bob", "writer")
        self.assertEqual(self.call("bob", "GET", "/pages/1")[1]["author"], "ann")
        self.assertEqual(self.call("bob", "GET", "/pages/2"), MISSING)
        self.assertEqual(self.titles("bob", "/search?q=heron"), ["Old heron"])
        self.assertCountEqual(self.titles("ann", "/search?q=heron"), ["Old heron", "Old draft"])
        self.assertEqual(self.call("bob", "PATCH", "/pages/1", {"draft": True}), FORBIDDEN)

    def test_old_page_keeps_its_author_when_moved(self):
        self.old_database()
        target = self.notebook("bob", ann="writer")
        self.assertEqual(self.call("ann", "PATCH", "/pages/1", {"notebook_id": target})[0], 200)
        self.assertEqual(self.call("bob", "GET", "/pages/1")[1]["author"], "ann")

    def test_deleted_notebook_is_gone_for_all(self):
        notebook = self.notebook(bob="writer")
        page = self.page(notebook, "Swift", "bob")
        self.assertEqual(self.call("ann", "DELETE", f"/notebooks/{notebook}"), (204, None))
        self.assertEqual(self.call("bob", "GET", f"/pages/{page}"), MISSING)
        self.assertEqual(self.call("bob", "GET", "/notebooks")[1], {"notebooks": []})
