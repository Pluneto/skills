import csv
import io
import json
import tempfile
import unittest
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


class Filling(SurveyTest):
    def test_send(self):
        status, headers, _ = self.call("POST", "/", [("travel", "Car"), ("people", "03"), ("seen", "Herons"), ("seen", "Otters")])
        self.assertEqual((status, headers["Location"]), (303, "/thanks"))
        row = read(self.answers)[1][0]
        self.assertEqual((row["travel"], row["people"], row["seen"], row["best"]), ("Car", "3", "Otters; Herons", ""))

    def test_mistakes_keep_answers(self):
        status, headers, text = self.call("POST", "/", [("people", "99"), ("best", "<otter>"), ("seen", "Otters")])
        self.assertEqual((status, headers["Cache-Control"]), (422, "no-store"))
        self.assertIn('href="#travel"', text)
        self.assertIn("Give a whole number from 0 to 60.", text)
        self.assertIn("&lt;otter&gt;", text)
        self.assertIn('value="Otters" checked', text)
        self.assertFalse(self.answers.exists())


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
