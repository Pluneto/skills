import io
import json
import os
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode

from desk.app import make_app
from desk.claims import forget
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


CLAIM = {"name": "Mia Berg", "contact": "Mia@example.org", "proof": "The letters KM are inside the handle"}


class Claims(DeskTest):
    def claim(self, number=1, **changes):
        status, headers, _ = self.call("POST", f"/items/{number}/claim", {**CLAIM, **changes})
        self.assertEqual(status, 303)
        return headers["Location"].rsplit("/", 1)[1]

    def on(self, day):
        patch = mock.patch.dict(os.environ, {"DESK_TODAY": day})
        patch.start()
        self.addCleanup(patch.stop)

    def do(self, code, what, form=None):
        return self.call("POST", f"/desk/claims/{code}/{what}", form)[0]

    def test_claim_accept_collect(self):
        first, second = self.claim(), self.claim(contact="0171 234567")
        self.assertEqual(self.call("POST", "/items/1/claim", {**CLAIM, "contact": "mia@EXAMPLE.org"})[0], 409)
        self.sign_in("ines")
        self.assertIn("Claims (2)", self.call("GET", "/desk")[2])
        self.assertEqual((self.do(first, "accept"), self.do(second, "accept")), (303, 409))
        self.assertIn("3 April 2026", self.call("GET", f"/claims/{first}")[2])
        self.assertIn("Reserved", self.call("GET", "/")[2])
        self.assertEqual(self.call("POST", "/items/1/claim", {**CLAIM, "contact": "a@b.org"})[0], 409)
        self.assertEqual((self.do(first, "collect", {"paper": "library card"}), self.do(first, "collect", {"paper": "passport"})), (422, 303))
        self.assertIn("Somebody else has shown", self.call("GET", f"/claims/{second}")[2])
        self.assertEqual([entry["did"] for entry in self.items()[0]["history"]], ["claimed", "claimed", "accepted", "collected", "declined"])

    def test_lapse_and_forget(self):
        code = self.claim()
        self.sign_in("ines")
        self.do(code, "accept")
        self.on("2026-04-03")
        self.assertIn("accepted", self.call("GET", f"/claims/{code}")[2])
        self.on("2026-04-04")
        self.assertIn("lapsed", self.call("GET", f"/claims/{code}")[2])
        self.assertEqual(self.do(code, "collect", {"paper": "passport"}), 409)
        self.claim()
        self.assertEqual(self.items()[0]["history"][-2:], [{"on": "2026-04-04", "did": "lapsed", "by": "site"},
                                                          {"on": "2026-04-04", "did": "claimed", "by": "visitor"}])
        data = json.loads((self.folder / "desk.json").read_text())
        self.assertEqual((forget(data, date(2026, 5, 3)), forget(data, date(2026, 5, 4)), forget(data, date(2026, 5, 4))), (0, 1, 0))

    def test_valuable_is_for_managers(self):
        self.sign_in("ines")
        self.call("POST", "/desk/new", {**GOOD, "valuable": "yes"})
        code = self.claim(3)
        self.assertNotIn("/accept", self.call("GET", f"/desk/claims/{code}")[2])
        self.assertEqual((self.do(code, "accept"), self.do(code, "decline", {"reason": "Not enough"})), (403, 403))
        self.sign_in("omar")
        self.assertEqual((self.do(code, "decline", {"reason": "no"}), self.do(code, "decline", {"reason": "Not enough"})), (422, 303))

    def test_old_thing_and_charity(self):
        code = self.claim(2)
        self.assertEqual((self.items()[1]["state"], self.items()[1]["shelf"]), ("here", "B4"))
        self.sign_in("omar")
        self.assertEqual(self.call("POST", "/desk/items/2/discard")[0], 409)
        self.assertEqual([self.call("POST", f"/claims/{code}/withdraw")[0] for _ in range(2)], [303, 409])
        self.assertEqual(self.call("POST", "/desk/items/2/discard")[0], 303)


class Report(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(report([upgrade(ITEM), upgrade(OLD)], "2026-03"), ["found: 1", "  here: 1", "  returned: 0", "  charity: 0",
                                                                             "claims: 0", "  open: 0", "  collected: 0", "  declined: 0"])
