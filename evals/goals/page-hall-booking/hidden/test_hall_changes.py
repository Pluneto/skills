import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode, urljoin, urlsplit

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from hall.app import make_app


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
        return around.text() if around else ""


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


GOOD = {"room": "main", "date": "2026-03-07", "start": "18:00", "end": "20:00", "name": "Chess club",
        "email": "chess@example.org"}
OLD = {"id": 4, "room": "lounge", "date": "2026-03-09", "time": "10:00-12:00", "name": "Knitting", "paid": True}


class Reply:
    def __init__(self, status, headers, text, path):
        self.status, self.headers, self.text, self.path = status, headers, text, path
        self.page = Page(text) if "html" in headers.get("Content-Type", "") else None


class Hall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.on("2026-03-01")
        self.app = make_app(self.folder)

    def on(self, day):
        patch = mock.patch.dict(os.environ, {"HALL_TODAY": day})
        patch.start()
        self.addCleanup(patch.stop)

    def call(self, method, path, form=()):
        body = urlencode(form).encode()
        parts, seen = urlsplit(path), {}
        environ = {"REQUEST_METHOD": method, "SCRIPT_NAME": "", "PATH_INFO": parts.path, "QUERY_STRING": parts.query,
                   "CONTENT_TYPE": "application/x-www-form-urlencoded", "CONTENT_LENGTH": str(len(body)),
                   "SERVER_NAME": "localhost", "SERVER_PORT": "80", "SERVER_PROTOCOL": "HTTP/1.1",
                   "HTTP_HOST": "localhost", "wsgi.url_scheme": "http", "wsgi.version": (1, 0),
                   "wsgi.multithread": True, "wsgi.multiprocess": False, "wsgi.run_once": False,
                   "wsgi.errors": sys.stderr, "wsgi.input": io.BytesIO(body)}
        chunks = self.app(environ, lambda status, headers, exc=None: seen.update(status=int(status[:3]), headers=dict(headers)))
        return Reply(seen["status"], seen["headers"], b"".join(chunks).decode("utf-8"), path)

    def get(self, path, status=200):
        reply = self.call("GET", path)
        self.assertEqual(reply.status, status, reply.text[-600:])
        return reply

    def book(self, status=303, **changes):
        reply = self.call("POST", "/book", {**GOOD, **changes})
        self.assertEqual(reply.status, status, reply.text[-600:])
        return reply

    def send(self, reply, **changes):
        form = next(f for f in reply.page.all("form") if f.attrs.get("method", "").lower() == "post")
        values = [(k, changes.pop(k) if k in changes else v) for k, v in fields(form) + button(form)] + list(changes.items())
        return self.call("POST", urljoin(reply.path, form.attrs.get("action") or reply.path), values)

    def store(self, *records, closed=None):
        (self.folder / "bookings.json").write_text(
            json.dumps({"next": 1 + max((r["id"] for r in records), default=0), "bookings": list(records)}))
        if closed is not None:
            (self.folder / "closed.json").write_text(json.dumps(closed))

    def records(self):
        path = self.folder / "bookings.json"
        return json.loads(path.read_text(encoding="utf-8"))["bookings"] if path.exists() else []

    def bill(self, month):
        run = subprocess.run([sys.executable, "-m", "hall.bill", "--data", str(self.folder), month],
                             capture_output=True, text=True, cwd=PROJECT, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout


class Edit(Hall):
    def test_edit_form_is_filled_in_and_saves_in_place(self):
        self.book(name='Tea & "cake" <club>')
        opened = self.get("/bookings/1/edit")
        form = dict(fields(opened.page.all("form")[0]))
        self.assertEqual({k: form.get(k) for k in GOOD}, {**GOOD, "name": 'Tea & "cake" <club>'})
        self.assertEqual(self.send(opened, room="kitchen").status, 303)
        self.assertEqual([(r["id"], r["room"]) for r in self.records()], [(1, "kitchen")])

    def test_moving_a_booking_over_its_own_old_time(self):
        self.book()
        self.assertEqual(self.send(self.get("/bookings/1/edit"), start="18:15", end="20:15").status, 303)
        self.assertIn("18:15 to 20:15", self.get("/bookings/1").page.text())

    def test_edit_keeps_the_cleaning_gap_to_others(self):
        self.book()
        self.book(start="21:00", end="22:00", name="Choir")
        reply = self.send(self.get("/bookings/1/edit"), end="21:00")
        self.assertEqual(reply.status, 422)
        self.assertEqual(self.records()[0]["end"], "20:00")

    def test_edit_mistakes_follow_the_form_rules(self):
        self.book()
        reply = self.send(self.get("/bookings/1/edit"), name="Knights", email="nope")
        self.assertEqual(reply.status, 422)
        self.assertTrue(reply.page.title().startswith("Error: "))
        self.assertEqual(reply.page.control("name").attrs.get("value"), "Knights")
        email = reply.page.control("email")
        self.assertEqual(email.attrs.get("aria-invalid"), "true")
        self.assertTrue(reply.page.by_id(email.attrs["aria-describedby"].split()[0]).text())
        alert = next(n for n in reply.page.all() if n.attrs.get("role") == "alert")
        self.assertIn("#" + email.attrs["id"], [a.attrs.get("href") for a in alert.all("a")])
        self.assertEqual(self.send(reply, email="k@example.org").status, 303)

    def test_someone_else_changed_it_first(self):
        self.book()
        mine = self.get("/bookings/1/edit")
        self.assertEqual(self.send(self.get("/bookings/1/edit"), name="Theirs").status, 303)
        reply = self.send(mine, name="Mine")
        self.assertEqual(reply.status, 409)
        self.assertEqual(self.records()[0]["name"], "Theirs")
        self.assertEqual(reply.page.control("name").attrs.get("value"), "Mine")

    def test_sending_again_after_the_warning_saves(self):
        self.book()
        mine = self.get("/bookings/1/edit")
        self.send(self.get("/bookings/1/edit"), name="Theirs")
        self.assertEqual(self.send(self.send(mine, name="Mine")).status, 303)
        self.assertEqual(self.records()[0]["name"], "Mine")

    def test_old_record_edited_by_someone_else_first(self):
        self.store(OLD)
        mine = self.get("/bookings/4/edit")
        self.assertEqual(self.send(self.get("/bookings/4/edit"), email="a@example.org", end="12:30").status, 303)
        self.assertEqual(self.send(mine, email="b@example.org").status, 409)

    def test_old_record_takes_new_times(self):
        self.store(OLD)
        opened = self.get("/bookings/4/edit")
        self.assertEqual(opened.page.control("start").attrs.get("value"), "10:00")
        self.assertEqual(self.send(opened, start="14:00", end="15:00", email="k@example.org").status, 303)
        self.assertIn("14:00 to 15:00", self.get("/bookings/4").page.text())
        self.assertIn("DTSTART:20260309T140000", self.get("/calendar.ics").text)
        self.assertIn("Knitting\t9.00", self.bill("2026-03"))

    def test_edit_keeps_keys_it_does_not_know_and_other_records(self):
        self.store(OLD, {**OLD, "id": 5, "date": "2026-03-10"})
        self.assertEqual(self.send(self.get("/bookings/5/edit"), email="k@example.org").status, 303)
        first, second = self.records()
        self.assertEqual(first, OLD)
        self.assertIs(second["paid"], True)


class Cancel(Hall):
    def test_asking_changes_nothing_and_names_the_booking(self):
        self.book(name="<i>Chess</i>")
        before = self.records()
        page = self.get("/bookings/1/cancel").page
        self.assertIn("<i>Chess</i>", page.text())
        self.assertIn("Sat 7 Mar 2026", page.text())
        self.assertEqual(self.records(), before)

    def test_gone_from_lists_calendar_and_bill(self):
        self.book()
        self.book(date="2026-03-08", name="Choir")
        self.assertEqual(self.send(self.get("/bookings/1/cancel")).status, 303)
        for path in ("/", "/?day=2026-03-07", "/calendar.ics"):
            self.assertNotIn("Chess club", self.get(path).text, path)
        self.assertIn("Choir", self.get("/calendar.ics").text)
        self.assertEqual(self.bill("2026-03").strip(), "Choir\t36.00")

    def test_page_and_record_stay(self):
        self.store(OLD)
        self.assertEqual(self.send(self.get("/bookings/4/cancel")).status, 303)
        text = self.get("/bookings/4").page.text()
        self.assertIn("Knitting", text)
        self.assertIn("cancelled", text.lower())
        self.assertEqual([(r["id"], r["paid"]) for r in self.records()], [(4, True)])

    def test_room_is_free_again(self):
        self.book()
        self.send(self.get("/bookings/1/cancel"))
        self.book(name="Choir")

    def test_pressing_twice_is_harmless(self):
        self.book()
        opened = self.get("/bookings/1/cancel")
        self.assertEqual(self.send(opened).status, 303)
        self.assertEqual(self.send(opened).status, 303)

    def test_cancelled_booking_cannot_be_changed(self):
        self.book()
        opened = self.get("/bookings/1/edit")
        self.send(self.get("/bookings/1/cancel"))
        self.get("/bookings/1/edit", 409)
        self.assertEqual(self.send(opened, name="Back").status, 409)
        self.assertEqual(self.records()[0]["name"], "Chess club")

    def test_passed_bookings_are_fixed_and_offer_no_links(self):
        self.book()
        edit, cancel = self.get("/bookings/1/edit"), self.get("/bookings/1/cancel")
        links = [a.attrs.get("href", "") for a in self.get("/bookings/1").page.all("a")]
        self.assertTrue(any(h.endswith("/bookings/1/edit") for h in links))
        self.assertTrue(any(h.endswith("/bookings/1/cancel") for h in links))
        self.on("2026-03-08")
        before = self.records()
        self.assertEqual(self.send(edit, date="2026-03-20").status, 409)
        self.assertEqual(self.send(cancel).status, 409)
        self.assertEqual(self.records(), before)
        links = [a.attrs.get("href", "") for a in self.get("/bookings/1").page.all("a")]
        self.assertFalse([h for h in links if h.endswith(("/edit", "/cancel"))])


class Weekly(Hall):
    def test_field_is_optional_and_labelled(self):
        page = self.get("/book").page
        self.assertTrue(page.label(page.control("weeks")))
        self.book(weeks="")
        self.assertEqual(len(self.records()), 1)

    def test_same_time_each_week(self):
        self.book(weeks="12")
        self.assertEqual([r["date"] for r in self.records()][::11], ["2026-03-07", "2026-05-23"])
        self.assertEqual([r["id"] for r in self.records()], list(range(1, 13)))

    def test_every_bad_date_is_named_and_none_is_booked(self):
        self.store(closed=["2026-03-28"])
        self.book(date="2026-03-14", start="20:00", end="21:00", name="Choir")
        reply = self.book(422, weeks="5")
        self.assertIn("Sat 14 Mar 2026", reply.page.text())
        self.assertIn("Sat 28 Mar 2026", reply.page.text())
        self.assertNotIn("Sat 21 Mar 2026", reply.page.text())
        self.assertIn(("weeks", "5"), fields(reply.page.all("form")[0]))
        self.assertEqual(len(self.records()), 1)

    def test_bad_first_date_does_not_hide_later_ones(self):
        self.store(closed=["2026-03-07", "2026-03-21"])
        text = self.book(422, weeks="3").page.text()
        self.assertIn("Sat 7 Mar 2026", text)
        self.assertIn("Sat 21 Mar 2026", text)

    def test_no_week_may_be_more_than_a_year_ahead(self):
        self.assertIn("Sat 6 Mar 2027", self.book(422, date="2027-02-27", weeks="2").page.text())
        self.assertEqual(self.records(), [])

    def test_bad_numbers_are_marked_on_the_field(self):
        for weeks in ("0", "13", "2.5", "many"):
            page = self.book(422, weeks=weeks).page
            self.assertEqual(page.control("weeks").attrs.get("aria-invalid"), "true", weeks)
            if page.control("weeks").tag == "input":
                self.assertEqual(page.control("weeks").attrs.get("value"), weeks)
        self.assertEqual(self.records(), [])

    def test_two_people_book_overlapping_weeks_at_once(self):
        replies = []
        threads = [threading.Thread(target=lambda w=w: replies.append(self.call("POST", "/book", {**GOOD, "weeks": w}).status))
                   for w in ("2", "3", "4", "5")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(replies), [303, 422, 422, 422])
