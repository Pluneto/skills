import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode

from desk.app import make_app
from desk.people import digest
from desk.report import report
from desk.store import upgrade

ITEM = {"id": 1, "what": "Blue umbrella", "kind": "umbrella", "found": "2026-03-02", "where": "Pool 1", "private": "KM inside",
        "valuable": False, "state": "here", "history": []}
OLD = {"id": 2, "what": "Scarf", "kind": "clothes", "found": "2024-11-03", "where": "Café", "private": "", "status": "in", "shelf": "B4"}
GOOD = {"what": "Red towel", "kind": "towel", "found": "2026-03-19", "where": "Sauna", "private": "a hole"}


class DeskTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        patch = mock.patch.dict(os.environ, {"DESK_TODAY": "2026-03-20"})
        patch.start()
        self.addCleanup(patch.stop)
        users = {name: {"role": role, "pin": digest(name, "1")} for name, role in (("ines", "desk"), ("omar", "manager"))}
        (self.folder / "users.json").write_text(json.dumps(users))
        (self.folder / "desk.json").write_text(json.dumps({"next": 3, "items": [ITEM, OLD]}))
        self.app, self.cookie, self.token = make_app(self.folder), "", ""

    def call(self, method, path, form=None):
        path, _, query = path.partition("?")
        body, seen = urlencode({"token": self.token, **(form or {})}).encode(), {}
        environ = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": query, "CONTENT_LENGTH": str(len(body)),
                   "HTTP_COOKIE": self.cookie, "wsgi.input": io.BytesIO(body)}
        chunks = self.app(environ, lambda status, headers: seen.update(status=int(status[:3]), headers=dict(headers)))
        return seen["status"], seen["headers"], b"".join(chunks).decode()

    def sign_in(self, user):
        status, headers, _ = self.call("POST", "/sign-in", {"user": user, "pin": "1"})
        self.assertEqual(status, 303)
        self.cookie = headers["Set-Cookie"].split(";")[0]
        self.token = re.search(r'name="token" value="([^"]+)"', self.call("GET", "/desk")[2])[1]

    def items(self):
        return json.loads((self.folder / "desk.json").read_text())["items"]


class Visitors(DeskTest):
    def test_list_and_item_hide_the_private_note(self):
        for path in ("/", "/items/1", "/items.json"):
            text = self.call("GET", path)[2]
            self.assertIn("Blue umbrella", text)
            self.assertNotIn("KM inside", text)
        self.assertIn("2 March 2026", self.call("GET", "/items/1")[2])

    def test_kind(self):
        self.assertNotIn("Scarf", self.call("GET", "/?kind=umbrella")[2])

    def test_staff_pages_need_signing_in(self):
        status, headers, _ = self.call("GET", "/desk/items/1")
        self.assertEqual((status, headers["Location"]), (303, "/sign-in?next=/desk/items/1"))
        self.assertEqual(self.call("POST", "/sign-in", {"user": "ines", "pin": "2"})[0], 422)


class Staff(DeskTest):
    def test_add(self):
        self.sign_in("ines")
        self.assertEqual(self.call("POST", "/desk/new", GOOD)[0], 303)
        self.assertEqual(self.items()[-1]["history"], [{"on": "2026-03-20", "did": "added", "by": "ines"}])
        status, _, text = self.call("POST", "/desk/new", {**GOOD, "found": "2026-03-21", "where": "<b>"})
        self.assertEqual(status, 422)
        self.assertIn('value="&lt;b&gt;"', text)

    def test_token(self):
        self.sign_in("ines")
        self.assertEqual(self.call("POST", "/desk/new", {**GOOD, "token": "x"})[0], 403)

    def test_charity(self):
        self.sign_in("ines")
        self.assertEqual(self.call("POST", "/desk/items/2/discard")[0], 403)
        self.sign_in("omar")
        self.assertEqual(self.call("POST", "/desk/items/1/discard")[0], 409)
        self.assertEqual(self.call("POST", "/desk/items/2/discard")[0], 303)
        self.assertEqual((self.items()[1]["state"], self.items()[1]["shelf"]), ("charity", "B4"))
        self.assertNotIn("Scarf", self.call("GET", "/")[2])


class Report(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(report([upgrade(ITEM), upgrade(OLD)], "2026-03"), ["found: 1", "  here: 1", "  returned: 0", "  charity: 0"])
