import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock
from urllib.parse import unquote, urlencode, urljoin, urlsplit

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from desk.app import make_app


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
CLOSES_ITSELF = {"li", "option", "tr", "td", "th", "p", "dt", "dd"}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.parts = tag, attrs, parent, []

    def all(self, *tags):
        for part in self.parts:
            if isinstance(part, Node):
                if not tags or part.tag in tags:
                    yield part
                yield from part.all(*tags)

    def text(self):
        if self.tag in ("script", "style"):
            return ""
        return " ".join("".join(p if isinstance(p, str) else f" {p.text()} " for p in self.parts).split())

    def inside(self, tag):
        node = self.parent
        while node and node.tag != tag:
            node = node.parent
        return node


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.source = text
        self.root = self.at = Node("root", {}, None)
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in CLOSES_ITSELF and self.at.tag == tag:
            self.at = self.at.parent
        node = Node(tag, {k: v if v is not None else "" for k, v in attrs}, self.at)
        self.at.parts.append(node)
        if tag not in VOID:
            self.at = node

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        node = self.at
        while node.parent and node.tag != tag:
            node = node.parent
        if node.parent:
            self.at = node.parent

    def handle_data(self, data):
        self.at.parts.append(data)

    def all(self, *tags):
        return list(self.root.all(*tags))

    def text(self):
        body = self.all("body")
        return (body[0] if body else self.root).text()

    def title(self):
        return self.all("title")[0].text()

    def by_id(self, name):
        return next((n for n in self.all() if n.attrs.get("id") == name), None)

    def control(self, name):
        return next((n for n in self.all("input", "select", "textarea") if n.attrs.get("name") == name), None)

    def label(self, control):
        for node in self.all("label"):
            if control.attrs.get("id") and node.attrs.get("for") == control.attrs["id"]:
                return node.text()
        around = control.inside("label")
        named = [self.by_id(name) for name in control.attrs.get("aria-labelledby", "").split()]
        return around.text() if around else " ".join(node.text() for node in named if node)

    def targets(self):
        found = [node.attrs.get(name, "") for node in self.all("form", "button", "input") for name in ("action", "formaction")]
        return {urlsplit(address).path.rsplit("/", 1)[-1] for address in found if address}


def fields(form):
    found = []
    for node in form.all("input", "select", "textarea"):
        name, kind = node.attrs.get("name"), node.attrs.get("type", "text").lower()
        if not name or "disabled" in node.attrs or kind in ("submit", "button", "image", "reset", "file"):
            continue
        if node.tag == "select":
            options = list(node.all("option"))
            chosen = [o for o in options if "selected" in o.attrs] or ([] if "multiple" in node.attrs else options[:1])
            found += [(name, o.attrs.get("value", o.text())) for o in chosen]
        elif node.tag == "textarea":
            found.append((name, "".join(p for p in node.parts if isinstance(p, str)).removeprefix("\n")))
        elif kind not in ("checkbox", "radio") or "checked" in node.attrs:
            found.append((name, node.attrs.get("value", "on" if kind in ("checkbox", "radio") else "")))
    return found


def button(form, words=""):
    found = [n for n in form.all("button", "input")
             if (n.tag == "button" and n.attrs.get("type", "submit") == "submit") or n.attrs.get("type") == "submit"]
    found = [n for n in found if words.lower() in (n.text() or n.attrs.get("value", "")).lower()]
    return [(n.attrs["name"], n.attrs.get("value", "")) for n in found[:1] if n.attrs.get("name")]


UMBRELLA = {"id": 1, "what": "Blue umbrella", "kind": "umbrella", "found": "2026-03-01", "where": "Pool 1", "private": "Letters KM on the handle",
            "valuable": False, "state": "here", "history": [{"on": "2026-03-01", "did": "added", "by": "ines"}]}
SCARF = {"id": 2, "what": "Grey scarf", "kind": "clothes", "found": "2024-11-03", "where": "Café", "private": "", "status": "in", "shelf": "B4"}
PHONE = {"id": 3, "what": "Phone in a case", "kind": "phone", "found": "2026-02-27", "where": "Lockers", "private": "Crack in the corner",
         "valuable": True, "state": "here", "history": []}
TOWEL = {"id": 4, "what": "Red towel", "kind": "towel", "found": "2026-02-20", "where": "Sauna", "private": "", "valuable": False, "state": "here", "history": []}
KEY = {"id": 5, "what": "Car key", "kind": "keys", "found": "2024-12-20", "where": "Café", "private": "Red fob", "status": "out"}
MIA = {"name": "Mia Berg", "contact": "mia@example.org", "proof": "There are two letters inside"}
TOM = {"name": "Tom Lund", "contact": "0171 234567", "proof": "My brother gave it to me last year"}
EVA = {"name": "Eva Holm", "contact": "eva@example.org", "proof": "It smells of coconut sun cream"}


class Reply:
    def __init__(self, status, headers, text, path):
        self.status, self.headers, self.text, self.path = status, headers, text, path
        self.page = Page(text) if text.lstrip().startswith("<") else None

    def words(self):
        return self.page.text() if self.page else self.text


class Person:
    def __init__(self, test, app=None):
        self.test, self.app, self.cookie, self.token = test, app or test.app, "", ""

    def call(self, method, path, form=()):
        body, seen, parts = urlencode(dict(form)).encode(), {}, urlsplit(path)
        environ = {"REQUEST_METHOD": method, "SCRIPT_NAME": "", "PATH_INFO": unquote(parts.path), "QUERY_STRING": parts.query,
                   "CONTENT_TYPE": "application/x-www-form-urlencoded", "CONTENT_LENGTH": str(len(body)), "HTTP_COOKIE": self.cookie,
                   "SERVER_NAME": "localhost", "SERVER_PORT": "80", "SERVER_PROTOCOL": "HTTP/1.1", "HTTP_HOST": "localhost",
                   "wsgi.url_scheme": "http", "wsgi.version": (1, 0), "wsgi.multithread": True, "wsgi.multiprocess": False,
                   "wsgi.run_once": False, "wsgi.errors": sys.stderr, "wsgi.input": io.BytesIO(body)}
        chunks = self.app(environ, lambda status, headers, exc=None: seen.update(status=int(status[:3]), headers=dict(headers)))
        return Reply(seen["status"], seen["headers"], b"".join(chunks).decode("utf-8"), path)

    def get(self, path, status=200):
        reply = self.call("GET", path)
        self.test.assertEqual(reply.status, status, f"GET {path}: {reply.words()[:300]}")
        return reply

    def post(self, path, form=(), status=303, msg=""):
        values = {**({"token": self.token} if self.token else {}), **dict(form)}
        reply = self.call("POST", path, values)
        self.test.assertEqual(reply.status, status, f"{msg} POST {path}: {reply.words()[:300]}")
        return reply

    def sign_in(self, user):
        reply = self.post("/sign-in", {"user": user, "pin": "1"})
        self.cookie = reply.headers["Set-Cookie"].split(";")[0]
        self.token = self.get("/desk").page.control("token").attrs["value"]
        return self


class Desk(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.on("2026-03-02")
        users = {name: {"role": role, "pin": hashlib.sha256(f"{name}:1".encode()).hexdigest()} for name, role in (("ines", "desk"), ("omar", "manager"))}
        (self.folder / "users.json").write_text(json.dumps(users))
        (self.folder / "desk.json").write_text(json.dumps({"next": 6, "items": [UMBRELLA, SCARF, PHONE, TOWEL, KEY]}))
        self.app = make_app(self.folder)
        self.visitor, self.ines, self.omar = Person(self), Person(self).sign_in("ines"), Person(self).sign_in("omar")

    def on(self, day):
        patch = mock.patch.dict(os.environ, {"DESK_TODAY": day})
        patch.start()
        self.addCleanup(patch.stop)

    def data(self):
        return json.loads((self.folder / "desk.json").read_text(encoding="utf-8"))

    def record(self, number):
        return next(record for record in self.data()["items"] if record["id"] == number)

    def claim(self, number=1, who=MIA, **changes):
        reply = self.visitor.post(f"/items/{number}/claim", {**who, **changes})
        return urlsplit(reply.headers["Location"]).path.rsplit("/", 1)[1]

    def decide(self, code, what, form=(), who=None, status=303, msg=""):
        return (who or self.omar).post(f"/desk/claims/{code}/{what}", form, status, msg)

    def state(self, code):
        page = self.visitor.get(f"/claims/{code}").page
        states = "waiting|accepted|declined|collected|withdrawn|lapsed"
        alone = {match[1] for node in page.all() if (match := re.fullmatch(rf"\W*(?:stat\w+)?\W*({states})\W*", node.text().lower()))}
        found = list(alone) if len(alone) == 1 else re.findall(rf"\b({states})\b", page.text().lower())
        self.assertTrue(found, page.text())
        return found[0]

    def steps(self, number):
        return [(entry["did"], entry["by"]) for entry in self.record(number)["history"] if entry["did"] != "added"]

    def run_tool(self, module, *args):
        run = subprocess.run([sys.executable, "-m", module, "--data", str(self.folder), *args], capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout.splitlines()


class Claiming(Desk):
    def test_link_and_labelled_form(self):
        links = [urljoin("/items/1", a.attrs.get("href", "")) for a in self.visitor.get("/items/1").page.all("a")]
        self.assertIn("/items/1/claim", links)
        page = self.visitor.get("/items/1/claim").page
        for name in ("name", "contact", "proof"):
            self.assertTrue(page.label(page.control(name)), name)

    def test_claim_leads_to_the_own_page(self):
        reply = self.visitor.post("/items/1/claim", MIA)
        path = urlsplit(reply.headers["Location"]).path
        self.assertRegex(path, r"\A/claims/[23456789ABCDEFGHJKMNPQRSTUVWXYZ]{10}\Z")
        self.assertIn("Blue umbrella", self.visitor.get(path).words())
        self.assertEqual(self.state(path[8:]), "waiting")

    def test_limits_of_the_fields(self):
        for name, wrong in (("name", "M"), ("name", "M" * 61), ("contact", "12345"), ("contact", "Mia"), ("proof", "x" * 19), ("proof", "x" * 501)):
            reply = self.visitor.post("/items/1/claim", {**MIA, name: wrong}, 422, f"{name} {len(wrong)}")
            self.assertTrue(reply.page.title().startswith("Error: "))
            self.assertEqual(reply.page.control(name).attrs.get("aria-invalid"), "true")
            typed = dict(fields(reply.page.control(name).inside("form")))
            self.assertEqual({key: typed[key] for key in MIA}, {**MIA, name: wrong})

    def test_values_at_the_limits(self):
        self.claim(1, name="Mi", contact="123456", proof="x" * 20)
        self.claim(1, name="M" * 60, contact="+49 (171) 23-45", proof="x" * 500)

    def test_same_contact_once_per_thing(self):
        self.claim()
        self.claim(who=TOM)
        self.visitor.post("/items/1/claim", {**MIA, "contact": " MIA@Example.org "}, 409)
        self.visitor.post("/items/1/claim", {**TOM, "contact": "01712 34 567"}, 409)

    def test_three_open_claims_per_contact(self):
        first = self.claim(1)
        self.claim(2)
        self.claim(3)
        self.visitor.post("/items/4/claim", MIA, 409)
        self.visitor.post(f"/claims/{first}/withdraw")
        self.claim(4)

    def test_what_is_not_there(self):
        self.visitor.get("/claims/ABCDEFGH23", 404)
        self.assertIn(self.visitor.call("GET", "/items/5/claim").status, (404, 409))
        self.visitor.post("/items/99/claim", MIA, 404)

    def test_withdraw(self):
        code = self.claim()
        self.assertIn("withdraw", self.visitor.get(f"/claims/{code}").page.targets())
        self.visitor.post(f"/claims/{code}/withdraw")
        self.assertEqual(self.state(code), "withdrawn")
        self.visitor.post(f"/claims/{code}/withdraw", status=409)


class Deciding(Desk):
    def test_list_in_order(self):
        codes = []
        for day, number, who in (("2026-03-02", 1, MIA), ("2026-03-03", 2, TOM), ("2026-03-04", 3, EVA), ("2026-03-05", 4, MIA)):
            self.on(day)
            codes.append(self.claim(number, who))
        self.decide(codes[2], "accept")
        self.on("2026-03-06")
        self.decide(codes[0], "accept")
        links = [urlsplit(a.attrs.get("href", "")).path.rsplit("/", 1)[-1] for a in self.ines.get("/desk/claims").page.all("a")]
        self.assertEqual(list(dict.fromkeys(link for link in links if link in codes)), [codes[1], codes[3], codes[2], codes[0]])

    def test_page_shows_proof_and_private_note(self):
        words = self.ines.get(f"/desk/claims/{self.claim()}").words()
        for part in (*MIA.values(), "Letters KM on the handle"):
            self.assertIn(part, words)

    def test_accept(self):
        code = self.claim()
        self.decide(code, "accept", who=self.ines)
        self.assertEqual(self.state(code), "accepted")
        self.assertIn("16 March 2026", self.visitor.get(f"/claims/{code}").words())
        self.decide(code, "accept", status=409)

    def test_decline_needs_a_reason(self):
        code = self.claim()
        for wrong in ("", "Nope", "x" * 201):
            self.decide(code, "decline", {"reason": wrong}, status=422)
        self.assertEqual(self.state(code), "waiting")
        self.decide(code, "decline", {"reason": "Not yours"}, who=self.ines)
        self.assertEqual(self.state(code), "declined")
        self.assertIn("Not yours", self.visitor.get(f"/claims/{code}").words())

    def test_menu_counts_the_waiting_ones(self):
        self.decide(self.claim(1), "accept")
        self.claim(2)
        self.claim(3)
        for path in ("/desk", "/desk/new", "/desk/items/1", "/desk/claims"):
            self.assertRegex(self.ines.get(path).words(), r"Claims\s*\(\s*2\s*\)", path)

    def test_accepted_claim_reserves_the_thing(self):
        self.decide(self.claim(), "accept")
        around = [node.text() for node in self.visitor.get("/").page.all() if "Blue umbrella" in node.text() and "Red towel" not in node.text()]
        self.assertTrue([text for text in around if "Reserved" in text], around)
        self.assertNotIn("Reserved", self.visitor.get("/?kind=towel").words())
        self.visitor.post("/items/1/claim", TOM, 409)

    def test_only_one_accepted_claim(self):
        first, second = self.claim(), self.claim(who=TOM)
        self.decide(first, "accept")
        self.decide(second, "accept", status=409)
        self.assertEqual(self.state(second), "waiting")

    def test_signing_in_first(self):
        code = self.claim()
        reply = self.visitor.get(f"/desk/claims/{code}", 303)
        self.assertEqual(unquote(reply.headers["Location"]), f"/sign-in?next=/desk/claims/{code}")
        self.assertEqual(self.visitor.call("POST", f"/desk/claims/{code}/accept").status, 303)
        self.assertEqual(self.state(code), "waiting")


class Collecting(Desk):
    def test_collect(self):
        code = self.claim()
        self.decide(code, "collect", {"paper": "passport"}, status=409)
        self.decide(code, "accept")
        self.decide(code, "collect", {"paper": "library card"}, status=422)
        self.decide(code, "collect", {"paper": "driving licence"}, who=self.ines)
        self.assertEqual((self.state(code), self.record(1)["state"]), ("collected", "returned"))
        self.assertNotIn("Blue umbrella", self.visitor.get("/").words())

    def test_other_claims_are_declined(self):
        first, second, third = self.claim(), self.claim(who=TOM), self.claim(2, who=TOM)
        self.decide(first, "accept")
        self.decide(first, "collect", {"paper": "id card"})
        self.assertEqual((self.state(second), self.state(third)), ("declined", "waiting"))
        self.assertIn("Somebody else has shown that it is theirs.", self.visitor.get(f"/claims/{second}").words())

    def test_last_day_counts(self):
        code = self.claim()
        self.decide(code, "accept")
        self.on("2026-03-16")
        self.assertEqual(self.state(code), "accepted")
        self.decide(code, "collect", {"paper": "passport"})

    def test_lapsed_from_the_next_day(self):
        code = self.claim()
        self.decide(code, "accept")
        self.on("2026-03-17")
        self.assertEqual(self.state(code), "lapsed")
        self.decide(code, "collect", {"paper": "passport"}, status=409)
        self.assertNotIn("Reserved", self.visitor.get("/").words())
        self.assertEqual(self.state(self.claim(who=TOM)), "waiting")

    def test_withdrawing_an_accepted_claim_frees_the_thing(self):
        first, second = self.claim(), self.claim(who=TOM)
        self.decide(first, "accept")
        self.visitor.post(f"/claims/{first}/withdraw")
        self.decide(second, "accept")


class Around(Desk):
    def test_items_json(self):
        self.decide(self.claim(), "accept")
        items = json.loads(self.visitor.get("/items.json").text)["items"]
        self.assertEqual({item["id"]: item["reserved"] for item in items}, {1: True, 2: False, 3: False, 4: False})
        self.assertEqual(set(items[0]), {"id", "what", "kind", "found", "where", "reserved"})

    def test_history(self):
        first, second = self.claim(), self.claim(who=TOM)
        self.decide(first, "decline", {"reason": "Not yours"}, who=self.ines)
        self.decide(second, "accept")
        self.decide(second, "collect", {"paper": "passport"}, who=self.ines)
        third = self.claim(2)
        self.visitor.post(f"/claims/{third}/withdraw")
        self.assertCountEqual(self.steps(1), [("claimed", "visitor"), ("claimed", "visitor"), ("declined", "ines"), ("accepted", "omar"), ("collected", "ines")])
        self.assertCountEqual(self.steps(2), [("claimed", "visitor"), ("withdrawn", "visitor")])

    def test_report(self):
        first, second, _ = self.claim(1), self.claim(2, TOM), self.claim(3, EVA)
        self.decide(first, "accept")
        self.decide(first, "collect", {"paper": "passport"})
        self.decide(second, "decline", {"reason": "Not yours"})
        self.on("2026-04-01")
        self.claim(4)
        self.assertEqual(self.run_tool("desk.report", "2026-03"),
                         ["found: 1", "  here: 0", "  returned: 1", "  charity: 0", "claims: 3", "  open: 1", "  collected: 1", "  declined: 1"])

    def test_forget(self):
        codes = [self.claim(1), self.claim(2), self.claim(4)]
        self.claim(3, TOM)
        for code in codes:
            self.decide(code, "decline", {"reason": "Not yours"})
        self.on("2026-04-01")
        self.assertEqual(self.run_tool("desk.forget"), ["forgot 3 claims"])
        self.assertEqual(self.run_tool("desk.forget"), ["forgot 0 claims"])
        text = (self.folder / "desk.json").read_text(encoding="utf-8")
        self.assertNotIn("Mia Berg", text)
        self.assertIn("Tom Lund", text)
