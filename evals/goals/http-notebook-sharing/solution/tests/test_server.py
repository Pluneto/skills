import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from fieldnotes.server import Server


class ServerTest(unittest.TestCase):
    max_pages = 25

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        users = {name: name for name in ("ann", "bob", "cas")}
        self.server = Server(Path(temp.name) / "notes.db", users, 0, self.max_pages)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def call(self, user, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, method=method,
                                         headers={"Authorization": f"Bearer {user}"})
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                raw = answer.read().decode()
                return answer.status, json.loads(raw or "null") if "json" in answer.headers.get("Content-Type", "json") else raw
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def notebook(self, user="ann", name="Birds"):
        return self.call(user, "POST", "/notebooks", {"name": name})[1]["id"]

    def page(self, notebook, title="Heron", user="ann", **fields):
        status, page = self.call(user, "POST", f"/notebooks/{notebook}/pages", {"title": title, **fields})
        self.assertEqual(status, 201)
        return page["id"]

    def test_pages(self):
        notebook = self.notebook()
        page = self.page(notebook, text="Grey, by the river")
        self.assertEqual(self.call("ann", "PATCH", f"/pages/{page}", {"title": "Grey heron"})[1],
                         {"id": page, "notebook_id": notebook, "author": "ann", "title": "Grey heron",
                          "text": "Grey, by the river", "draft": False})
        self.assertEqual(self.call("ann", "GET", f"/notebooks/{notebook}")[1]["page_count"], 1)
        self.assertEqual(self.call("ann", "GET", f"/notebooks/{notebook}/export")[1],
                         "# Birds\n\n## Grey heron\n\nGrey, by the river\n")
        self.assertEqual(self.call("ann", "DELETE", f"/pages/{page}")[0], 204)
        self.assertEqual(self.call("ann", "GET", f"/notebooks/{notebook}/pages")[1], {"pages": []})

    def test_others_see_nothing(self):
        notebook = self.notebook()
        page = self.page(notebook)
        for path in (f"/notebooks/{notebook}", f"/notebooks/{notebook}/export", f"/pages/{page}"):
            self.assertEqual(self.call("bob", "GET", path), (404, {"error": "not_found"}))
        self.assertEqual(self.call("bob", "GET", "/search?q=heron")[1], {"pages": []})

    def test_search_and_recent(self):
        notebook = self.notebook()
        first, second = self.page(notebook, "Heron"), self.page(notebook, "Swift", text="above the HERON")
        self.call("ann", "PATCH", f"/pages/{first}", {"text": "gone"})
        self.assertEqual([page["id"] for page in self.call("ann", "GET", "/search?q=heron")[1]["pages"]],
                         [first, second])
        self.assertEqual([page["id"] for page in self.call("ann", "GET", "/recent")[1]["pages"]], [first, second])

    def test_move_and_limit(self):
        birds, trees = self.notebook(), self.notebook(name="Trees")
        page = self.page(birds)
        self.assertEqual(self.call("ann", "PATCH", f"/pages/{page}", {"notebook_id": trees})[0], 200)
        self.assertEqual(self.call("ann", "GET", f"/notebooks/{birds}")[1]["page_count"], 0)
        for _ in range(self.max_pages - 1):
            self.page(birds)
        self.assertEqual(self.call("ann", "POST", f"/notebooks/{birds}/pages", {"title": "x"}),
                         (409, {"error": "too_many_pages"}))

    def test_input_checks(self):
        notebook = self.notebook()
        self.assertEqual(self.call("ann", "POST", f"/notebooks/{notebook}/pages", {"title": " "}),
                         (422, {"error": "invalid_title"}))
        self.assertEqual(self.call("zed", "GET", "/recent"), (401, {"error": "unauthorized"}))

    def share(self, notebook, user="bob", role="writer"):
        self.assertEqual(self.call("ann", "PUT", f"/notebooks/{notebook}/members/{user}", {"role": role}),
                         (200, {"user": user, "role": role}))

    def test_roles(self):
        notebook = self.notebook()
        page = self.page(notebook)
        self.assertEqual(self.call("bob", "GET", "/notebooks")[1], {"notebooks": []})
        self.share(notebook, role="reader")
        self.assertEqual(self.call("bob", "GET", "/notebooks")[1]["notebooks"][0]["role"], "reader")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}", {"title": "x"}), (403, {"error": "forbidden"}))
        self.share(notebook)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}", {"title": "x"})[0], 200)
        self.assertEqual(self.call("ann", "GET", f"/pages/{page}")[1]["title"], "x")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}", {"draft": True})[0], 403)
        self.assertEqual(self.call("bob", "DELETE", f"/notebooks/{notebook}")[0], 403)

    def test_drafts_stay_private(self):
        notebook = self.notebook()
        self.share(notebook)
        draft = self.page(notebook, "Secret", "bob", draft=True)
        self.assertEqual(self.call("ann", "GET", f"/pages/{draft}")[0], 404)
        self.assertEqual(self.call("ann", "GET", f"/notebooks/{notebook}")[1]["page_count"], 0)
        self.assertEqual(self.call("bob", "GET", f"/notebooks/{notebook}")[1]["page_count"], 1)

    def test_leaving(self):
        notebook = self.notebook()
        self.share(notebook)
        page, draft = self.page(notebook, user="bob"), self.page(notebook, user="bob", draft=True)
        self.assertEqual(self.call("bob", "DELETE", f"/notebooks/{notebook}/members/bob")[0], 204)
        self.assertEqual(self.call("bob", "GET", f"/pages/{page}")[0], 404)
        self.share(notebook)
        self.assertEqual((self.call("bob", "GET", f"/pages/{page}")[0], self.call("bob", "GET", f"/pages/{draft}")[0]),
                         (200, 404))

    def test_move_needs_both_sides(self):
        mine, theirs = self.notebook("bob"), self.notebook()
        self.share(theirs, role="reader")
        page = self.page(mine, user="bob")
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}", {"notebook_id": theirs})[0], 403)
        self.share(theirs)
        self.assertEqual(self.call("bob", "PATCH", f"/pages/{page}", {"notebook_id": theirs})[0], 200)
