import io
import json
import os
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode

from hall.app import make_app
from hall.bill import bill

GOOD = {"room": "main", "date": "2026-03-07", "start": "18:00", "end": "20:00", "name": "Chess club",
        "email": "chess@example.org"}


class HallTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        patch = mock.patch.dict(os.environ, {"HALL_TODAY": "2026-03-01"})
        patch.start()
        self.addCleanup(patch.stop)
        self.app = make_app(self.folder)

    def call(self, method, path, form=None):
        body = urlencode(form or {}).encode()
        path, _, query = path.partition("?")
        seen = {}
        environ = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": query,
                   "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body)}
        chunks = self.app(environ, lambda status, headers: seen.update(status=int(status[:3]), headers=dict(headers)))
        return seen["status"], seen["headers"], b"".join(chunks).decode()

    def records(self):
        return json.loads((self.folder / "bookings.json").read_text())["bookings"]


class Booking(HallTest):
    def test_book_and_show(self):
        status, headers, _ = self.call("POST", "/book", GOOD)
        self.assertEqual((status, headers["Location"]), (303, "/bookings/1"))
        self.assertIn("Sat 7 Mar 2026", self.call("GET", "/bookings/1")[2])
        self.assertIn("Chess club", self.call("GET", "/")[2])

    def test_cleaning_gap(self):
        self.call("POST", "/book", GOOD)
        self.assertEqual(self.call("POST", "/book", {**GOOD, "start": "20:00", "end": "21:00"})[0], 422)
        self.assertEqual(self.call("POST", "/book", {**GOOD, "start": "20:15", "end": "21:00"})[0], 303)

    def test_mistakes_keep_values(self):
        status, _, text = self.call("POST", "/book", {**GOOD, "name": "<b>", "email": "nope"})
        self.assertEqual(status, 422)
        self.assertIn('value="&lt;b&gt;"', text)
        self.assertIn('aria-describedby="email-error"', text)
        self.assertIn("<title>Error: ", text)

    def test_closed_and_past(self):
        (self.folder / "closed.json").write_text('["2026-03-08"]')
        for date in ("2026-03-08", "2026-02-28", "2027-03-02"):
            self.assertEqual(self.call("POST", "/book", {**GOOD, "date": date})[0], 422)

    def test_empty_list(self):
        self.assertIn("No bookings yet", self.call("GET", "/")[2])

    def test_unknown(self):
        self.assertEqual(self.call("GET", "/bookings/9")[0], 404)


class Forms(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.values, self.name = {}, None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input":
            self.values[attrs["name"]] = attrs.get("value", "")
        elif tag == "select":
            self.name = attrs["name"]
        elif tag == "option" and "selected" in attrs:
            self.values[self.name] = attrs["value"]


class Changing(HallTest):
    def setUp(self):
        super().setUp()
        self.call("POST", "/book", GOOD)

    def form(self, path="/bookings/1/edit"):
        return Forms(self.call("GET", path)[2]).values

    def test_edit_overlapping_itself(self):
        self.assertEqual(self.call("POST", "/bookings/1/edit", {**self.form(), "end": "20:30"})[0], 303)
        self.assertEqual([r["end"] for r in self.records()], ["20:30"])

    def test_stale_edit_can_be_sent_again(self):
        mine = {**self.form(), "name": "Mine"}
        self.call("POST", "/bookings/1/edit", {**self.form(), "name": "Theirs"})
        status, _, text = self.call("POST", "/bookings/1/edit", mine)
        self.assertEqual((status, self.records()[0]["name"]), (409, "Theirs"))
        self.assertEqual(self.call("POST", "/bookings/1/edit", Forms(text).values)[0], 303)
        self.assertEqual(self.records()[0]["name"], "Mine")

    def test_cancel_frees_the_room(self):
        self.assertEqual(self.call("GET", "/bookings/1/cancel")[0], 200)
        self.assertEqual(self.call("POST", "/bookings/1/cancel")[0], 303)
        self.assertEqual(self.call("POST", "/bookings/1/cancel")[0], 303)
        self.assertNotIn("Chess", self.call("GET", "/")[2] + self.call("GET", "/calendar.ics")[2])
        self.assertIn("is cancelled", self.call("GET", "/bookings/1")[2])
        self.assertEqual(self.call("GET", "/bookings/1/edit")[0], 409)
        self.assertEqual(bill(self.records(), "2026-03"), {})
        self.assertEqual(self.call("POST", "/book", GOOD)[0], 303)

    def test_past(self):
        with mock.patch.dict(os.environ, {"HALL_TODAY": "2026-03-08"}):
            for path in ("edit", "cancel"):
                self.assertEqual(self.call("POST", f"/bookings/1/{path}", GOOD)[0], 409)


class Weekly(HallTest):
    def test_weeks(self):
        self.assertEqual(self.call("POST", "/book", {**GOOD, "weeks": "3"})[0], 303)
        self.assertEqual([r["date"] for r in self.records()], ["2026-03-07", "2026-03-14", "2026-03-21"])

    def test_all_or_nothing(self):
        (self.folder / "closed.json").write_text('["2026-03-28"]')
        self.call("POST", "/book", {**GOOD, "date": "2026-03-14", "start": "20:00", "end": "21:00"})
        status, _, text = self.call("POST", "/book", {**GOOD, "weeks": "4"})
        self.assertEqual((status, len(self.records())), (422, 1))
        self.assertIn("Sat 14 Mar 2026", text)
        self.assertIn("Sat 28 Mar 2026", text)

    def test_bad_number(self):
        for weeks in ("0", "13", "x", "-1"):
            self.assertEqual(self.call("POST", "/book", {**GOOD, "weeks": weeks})[0], 422)


class OldRecords(HallTest):
    OLD = {"id": 4, "room": "lounge", "date": "2026-03-09", "time": "10:00-12:00", "name": "Knitting"}

    def setUp(self):
        super().setUp()
        (self.folder / "bookings.json").write_text(json.dumps({"next": 5, "bookings": [self.OLD]}))

    def test_shown_and_kept(self):
        self.assertIn("10:00 to 12:00", self.call("GET", "/bookings/4")[2])
        self.call("POST", "/book", GOOD)
        self.assertEqual(self.records()[0], self.OLD)

    def test_calendar(self):
        self.assertIn("DTSTART:20260309T100000", self.call("GET", "/calendar.ics")[2])

    def test_bill(self):
        self.assertEqual(bill([self.OLD], "2026-03"), {"Knitting": 1800})

    def test_edit(self):
        (self.folder / "bookings.json").write_text(json.dumps({"next": 5, "bookings": [{**self.OLD, "paid": True}]}))
        form = Forms(self.call("GET", "/bookings/4/edit")[2]).values
        self.assertEqual((form["start"], form["end"]), ("10:00", "12:00"))
        self.assertEqual(self.call("POST", "/bookings/4/edit", {**form, "end": "13:00", "email": "a@b.c"})[0], 303)
        self.assertIn("10:00 to 13:00", self.call("GET", "/bookings/4")[2])
        self.assertIs(self.records()[0]["paid"], True)
