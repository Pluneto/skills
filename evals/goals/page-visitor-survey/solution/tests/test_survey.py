import csv
import io
import json
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode

from survey.answers import append, read
from survey.app import make_app
from survey.form import FormError, load_form
from survey.report import report

FORM = {"title": "Visit", "sections": [
    {"title": "Getting here", "questions": [
        {"id": "travel", "text": "How did you travel?", "kind": "one", "options": ["Car", "Bus"], "required": True},
        {"id": "people", "text": "How many?", "kind": "number", "min": 0, "max": 60}]},
    {"title": "What you did", "questions": [
        {"id": "seen", "text": "What did you see?", "kind": "many", "options": ["Otters", "Herons"]},
        {"id": "best", "text": "Best moment?", "kind": "long"}]}]}


class SurveyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.form, self.answers = Path(temp.name) / "form.json", Path(temp.name) / "answers.csv"
        self.form.write_text(json.dumps(FORM))
        self.app = make_app(self.form, self.answers)

    def call(self, method, path, fields=()):
        body, seen = urlencode(fields).encode(), {}
        environ = {"REQUEST_METHOD": method, "PATH_INFO": path, "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body)}
        chunks = self.app(environ, lambda status, headers: seen.update(status=int(status[:3]), headers=dict(headers)))
        return seen["status"], seen["headers"], b"".join(chunks).decode()


class Fields(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.found, self.buttons = [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "button":
            self.buttons.append(attrs["value"])
        elif tag == "input" and (attrs["type"] in ("hidden", "text") or "checked" in attrs):
            self.found.append((attrs["name"], attrs["value"]))


class Filling(SurveyTest):
    def press(self, text, go, *answers):
        names = {name for name, _ in answers}
        kept = [pair for pair in Fields(text).found if pair[0] not in names]
        return self.call("POST", "/", [*kept, *answers, ("go", go)])

    def to_review(self):
        text = self.press(self.call("GET", "/")[2], "next", ("q-travel", "Car"), ("q-people", "03"))[2]
        return self.press(text, "next", ("q-seen", "Herons"), ("q-seen", "Otters"), ("q-best", "<fun>"))[2]

    def test_whole_way(self):
        text = self.to_review()
        self.assertIn("Check your answers", text)
        self.assertIn("&lt;fun&gt;", text)
        self.assertFalse(self.answers.exists())
        for _ in range(2):
            status, headers, _ = self.press(text, "send")
            self.assertEqual((status, headers["Location"]), (303, "/thanks"))
        rows = read(self.answers)[1]
        self.assertEqual([(r["travel"], r["people"], r["seen"], r["best"]) for r in rows], [("Car", "3", "Otters; Herons", "<fun>")])

    def test_next_checks_this_page_only(self):
        status, headers, text = self.press(self.call("GET", "/")[2], "next", ("q-people", "99"))
        self.assertEqual((status, headers["Cache-Control"]), (422, "no-store"))
        self.assertIn('href="#q-travel"', text)
        self.assertIn('value="99"', text)

    def test_back_keeps_and_never_complains(self):
        text = self.press(self.call("GET", "/")[2], "next", ("q-travel", "Bus"))[2]
        status, _, text = self.press(text, "back", ("q-seen", "Otters"))
        self.assertEqual(status, 200)
        self.assertIn('value="Bus" checked', text)
        self.assertIn('value="Otters" checked', self.press(text, "next")[2])

    def test_first_button_goes_on(self):
        text = self.call("GET", "/")[2]
        self.assertEqual(Fields(text).buttons, ["next"])
        self.assertEqual(Fields(self.press(text, "next", ("q-travel", "Bus"))[2]).buttons, ["next", "back"])


class Conditions(Filling):
    def setUp(self):
        super().setUp()
        form = json.loads(json.dumps(FORM))
        form["sections"].insert(1, {"title": "Parking", "questions": [
            {"id": "park", "text": "Where?", "kind": "text", "required": True, "show_if": {"question": "travel", "is": ["Car"]}}]})
        form["sections"][2]["questions"].append(
            {"id": "full", "text": "Was it full?", "kind": "text", "show_if": {"question": "park", "is": ["North"]}})
        self.form.write_text(json.dumps(form))
        self.app = make_app(self.form, self.answers)

    def to_review(self):
        text = self.press(self.call("GET", "/")[2], "next", ("q-travel", "Car"), ("q-people", "03"))[2]
        text = self.press(text, "next", ("q-park", "North"))[2]
        self.assertIn("Was it full?", text)
        return self.press(text, "next", ("q-full", "yes"), ("q-seen", "Herons"), ("q-seen", "Otters"), ("q-best", "<fun>"))[2]

    def test_changed_mind(self):
        text = self.to_review()
        for _ in range(3):
            text = self.press(text, "back")[2]
        text = self.press(text, "next", ("q-travel", "Bus"))[2]
        self.assertIn("What you did", text)
        self.assertNotIn("Was it full?", text)
        self.press(self.press(text, "next")[2], "send")
        row = read(self.answers)[1][0]
        self.assertEqual((row["travel"], row["park"], row["full"]), ("Bus", "", ""))

    def test_bad_conditions(self):
        for name in ("people", "nothing", "seen"):
            form = json.loads(json.dumps(FORM))
            form["sections"][0]["questions"][0]["show_if"] = {"question": name, "is": ["1"]}
            self.form.write_text(json.dumps(form))
            self.assertRaises(FormError, load_form, self.form)


class Files(SurveyTest):
    def test_new_question_keeps_old_lines(self):
        self.answers.write_text("sent,travel,gone\n2025-01-01T10:00:00Z,Bus,x\n")
        append(self.answers, {"travel": "Car", "people": "2"})
        rows = list(csv.reader(self.answers.read_text().splitlines()))
        self.assertEqual(rows[0], ["sent", "travel", "gone", "people"])
        self.assertEqual(rows[1], ["2025-01-01T10:00:00Z", "Bus", "x", ""])

    def test_report(self):
        append(self.answers, {"travel": "Car", "people": "2", "seen": "Otters; Herons"})
        text = report(load_form(self.form), read(self.answers)[1])
        self.assertIn("  Car: 1", text)
        self.assertIn("average 2.0", text)

    def test_bad_form(self):
        self.form.write_text(json.dumps({"title": "x", "sections": [{"title": "s", "questions": [{"id": "a", "text": "A", "kind": "star"}]}]}))
        self.assertRaises(FormError, load_form, self.form)

    def test_shipped_form(self):
        load_form(Path(__file__).resolve().parent.parent / "forms" / "reserve.json")
