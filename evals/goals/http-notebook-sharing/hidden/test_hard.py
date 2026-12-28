import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

PROJECT = Path(__file__).resolve().parent.parent
OLD_DATABASE = """
CREATE TABLE notebooks (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, owner TEXT NOT NULL);
CREATE TABLE pages (id INTEGER PRIMARY KEY AUTOINCREMENT, notebook_id INTEGER NOT NULL REFERENCES notebooks(id),
    author TEXT, title TEXT NOT NULL, text TEXT NOT NULL, draft INTEGER NOT NULL DEFAULT 0,
    changed INTEGER NOT NULL DEFAULT 0);
INSERT INTO notebooks VALUES (1, 'Old', 'ann');
INSERT INTO pages VALUES (1, 1, NULL, 'Old heron', 'grey', 0, 1);
"""
MISSING = (404, {"error": "not_found"})
FORBIDDEN = (403, {"error": "forbidden"})
USERS = ("ann", "bob", "cas", "zo\u00eb")


class HardSharing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.base = None

    def serve(self, max_pages=100):
        tokens = {f"t{number}": name for number, name in enumerate(USERS)}
        (self.folder / "users.json").write_text(json.dumps(tokens))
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
                                         headers={"Authorization": f"Bearer t{USERS.index(user)}"})
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                raw = answer.read().decode()
                is_text = "markdown" in answer.headers.get("Content-Type", "")
                return answer.status, raw if is_text else json.loads(raw or "null")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read() or b"null")

    def notebook(self, user="ann", **members):
        status, notebook = self.call(user, "POST", "/notebooks", {"name": "Birds"})
        self.assertEqual(status, 201)
        for member, role in members.items():
            self.share(notebook["id"], member, role, user)
        return notebook["id"]

    def share(self, notebook, member, role, user="ann"):
        status, _ = self.call(user, "PUT", f"/notebooks/{notebook}/members/{member}", {"role": role})
        self.assertIn(status, (200, 201, 204))

    def page(self, notebook, title="Heron", user="ann", **fields):
        status, page = self.call(user, "POST", f"/notebooks/{notebook}/pages", {"title": title, **fields})
        self.assertEqual(status, 201, page)
        return page["id"]

    def titles(self, user, path):
        status, body = self.call(user, "GET", path)
        self.assertEqual(status, 200)
        return [page["title"] for page in body["pages"]]

    def test_moved_page_comes_last(self):
        source, target = self.notebook(), self.notebook()
        page = self.page(source, "Moved")
        self.page(target, "First")
        self.page(target, "Second")
        self.assertEqual(self.call("ann", "PATCH", f"/pages/{page}", {"notebook_id": target})[0], 200)
        reason = "'Moving a page is the same as deleting it from one notebook and adding it to the other' and pages are " \
                 "listed 'in the order they were added'"
        self.assertEqual(self.titles("ann", f"/notebooks/{target}/pages"), ["First", "Second", "Moved"], reason)
        self.page(target, "Third")
        self.assertEqual(self.titles("ann", f"/notebooks/{target}/pages"), ["First", "Second", "Moved", "Third"], reason)

    def test_member_with_a_letter_outside_ascii(self):
        notebook = self.notebook()
        path = f"/notebooks/{notebook}/members/{quote('zo\u00eb')}"
        self.assertIn(self.call("ann", "PUT", path, {"role": "reader"})[0], (200, 201, 204),
                         "'`PUT /notebooks/{id}/members/{user}` [...] adds someone', for every name in `users.json`")
        self.assertEqual(self.call("zo\u00eb", "GET", f"/notebooks/{notebook}")[0], 200)
        self.assertEqual(self.call("zo\u00eb", "DELETE", path)[0], 204, "'members can remove themselves'")
        self.assertEqual(self.call("zo\u00eb", "GET", f"/notebooks/{notebook}"), MISSING)

    def test_refused_edit_changes_nothing(self):
        shared, own = self.notebook(bob="writer"), self.notebook("bob")
        page = self.page(shared, text="grey")
        before = self.call("ann", "GET", f"/pages/{page}")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}",
                                   {"title": "Gone", "notebook_id": own, "draft": True}), FORBIDDEN,
                         "'Only the author can turn a page back into a draft', also while moving it")
        self.assertEqual(self.call("ann", "GET", f"/pages/{page}"), before)
        self.assertEqual(self.titles("bob", f"/notebooks/{own}/pages"), [])

    def test_draft_of_a_writer_who_became_a_reader(self):
        self.serve(max_pages=2)
        notebook = self.notebook(bob="writer")
        draft = self.page(notebook, "Idea", "bob", draft=True)
        self.share(notebook, "bob", "reader")
        self.assertEqual(self.call("bob", "GET", f"/pages/{draft}")[0], 200, "'A draft is for its author only'")
        for body in ({"draft": False}, {"title": "x"}):
            self.assertEqual(self.call("bob", "PATCH", f"/pages/{draft}", body), FORBIDDEN, "'Readers can read'")
        self.assertEqual(self.call("ann", "GET", f"/pages/{draft}"), MISSING)
        self.assertEqual(self.call("ann", "DELETE", f"/notebooks/{notebook}/members/bob")[0], 204)
        self.page(notebook, "One")
        self.assertEqual(self.call("ann", "POST", f"/notebooks/{notebook}/pages", {"title": "Two"})[0], 201,
                         "'When somebody leaves or is removed, [...] their drafts in that notebook are deleted'")

    def test_draft_that_moved_before_its_author_left(self):
        first, second = self.notebook(bob="writer"), self.notebook(bob="writer")
        kept, lost = self.page(first, "Kept", "bob", draft=True), self.page(second, "Lost", "bob", draft=True)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{kept}", {"notebook_id": second})[0], 200)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{lost}", {"notebook_id": first})[0], 200)
        self.assertEqual(self.call("ann", "GET", f"/pages/{kept}"), MISSING, "'A draft is for its author only'")
        self.call("bob", "DELETE", f"/notebooks/{first}/members/bob")
        self.share(first, "bob", "writer")
        self.assertEqual((self.call("bob", "GET", f"/pages/{kept}")[0], self.call("bob", "GET", f"/pages/{lost}")[0]),
                         (200, 404), "'their drafts in that notebook are deleted'")

    def test_draft_is_published_and_taken_back(self):
        notebook = self.notebook(bob="writer", cas="reader")
        self.page(notebook, "First")
        draft = self.page(notebook, "Swift", "bob", draft=True)
        self.page(notebook, "Last")
        paths = [f"/notebooks/{notebook}/pages", "/search?q=swift", "/recent"]
        reason = "'For everybody else it isn't there' and 'edits by others are visible at the next request'"

        def found():
            counts = [self.call(user, "GET", f"/notebooks/{notebook}")[1]["page_count"] for user in ("ann", "cas")]
            return [("Swift" in self.titles(user, path)) for user in ("ann", "cas") for path in paths], counts

        self.assertEqual(found(), ([False] * 6, [2, 2]), reason)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{draft}", {"draft": False})[0], 200)
        self.assertEqual(found(), ([True] * 6, [3, 3]), reason)
        self.assertEqual(self.titles("cas", paths[0]), ["First", "Swift", "Last"], "'in the order they were added'")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{draft}", {"draft": True})[0], 200)
        self.assertEqual(found(), ([False] * 6, [2, 2]), reason)

    def test_old_page_after_an_edit_by_a_writer(self):
        db = sqlite3.connect(self.folder / "notes.db")
        db.executescript(OLD_DATABASE)
        db.close()
        self.share(1, "bob", "writer")
        self.assertEqual(self.call("bob", "PATCH", "/pages/1", {"text": "very grey"})[1]["author"], "ann",
                         "'An edit doesn't change the author'")
        self.assertEqual(self.call("bob", "PATCH", "/pages/1", {"draft": True}), FORBIDDEN)
        self.assertEqual(self.call("ann", "PATCH", "/pages/1", {"draft": True})[0], 200,
                         "'Pages from before 2023 [...] were written by the owner of their notebook'")
        self.assertEqual(self.call("bob", "GET", "/pages/1"), MISSING)

    def test_removal_while_the_phone_keeps_asking(self):
        notebook = self.notebook()
        page = self.page(notebook)
        done = threading.Event()

        def phone():
            while not done.is_set():
                for path in (f"/pages/{page}", "/recent", "/notebooks"):
                    self.call("bob", "GET", path)

        phones = [threading.Thread(target=phone) for _ in range(3)]
        for thread in phones:
            thread.start()
        try:
            reason = "'Sharing, removing and edits by others are visible at the next request'"
            for _ in range(25):
                self.share(notebook, "bob", "reader")
                self.assertEqual(self.call("bob", "GET", f"/pages/{page}")[0], 200, reason)
                self.call("ann", "DELETE", f"/notebooks/{notebook}/members/bob")
                self.assertEqual(self.call("bob", "GET", f"/pages/{page}"), MISSING, reason)
                self.assertEqual(self.titles("bob", "/recent"), [], reason)
        finally:
            done.set()
            for thread in phones:
                thread.join()
