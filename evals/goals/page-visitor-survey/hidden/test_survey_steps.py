import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlencode, urljoin, urlsplit

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from survey.app import make_app
from survey.form import FormError, load_form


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


def ask(name, text, kind="text", **more):
    return {"id": name, "text": text, "kind": kind, **more}


FORM = {"title": "Visit", "sections": [
    {"title": "Getting here", "questions": [
        ask("travel", "How did you travel?", "one", options=["Car", "Bus", "Bike"], required=True),
        ask("people", "How many people?", "number", min=0, max=60, required=True)]},
    {"title": "Parking", "questions": [
        ask("place", "Where did you park?", "one", options=["North", "South"], required=True,
            show_if={"question": "travel", "is": ["Car", "Bike"]})]},
    {"title": "What you did", "questions": [
        ask("seen", "What did you see?", "many", options=["Otters", "Herons", "Owls"]),
        ask("full", "Was the car park full?", show_if={"question": "place", "is": ["North"]}),
        ask("best", "Best moment?", "long")]},
    {"title": "Animals", "questions": [
        ask("where", "Where were they?", show_if={"question": "seen", "is": ["Otters", "Owls"]})]}]}


class Visitor:
    def __init__(self, test, app):
        self.test, self.app, self.answers, self.chosen = test, app, {}, {}
        self.load("GET", "/")

    def load(self, method, path, form=()):
        body, seen, parts = urlencode(form).encode(), {}, urlsplit(path)
        environ = {"REQUEST_METHOD": method, "SCRIPT_NAME": "", "PATH_INFO": parts.path, "QUERY_STRING": parts.query,
                   "CONTENT_TYPE": "application/x-www-form-urlencoded", "CONTENT_LENGTH": str(len(body)),
                   "SERVER_NAME": "localhost", "SERVER_PORT": "80", "SERVER_PROTOCOL": "HTTP/1.1",
                   "wsgi.url_scheme": "http", "wsgi.version": (1, 0), "wsgi.multithread": True,
                   "wsgi.multiprocess": False, "wsgi.run_once": False, "wsgi.errors": sys.stderr,
                   "wsgi.input": io.BytesIO(body)}
        chunks = self.app(environ, lambda status, headers, exc=None: seen.update(status=int(status[:3]), headers=dict(headers)))
        text = b"".join(chunks).decode("utf-8")
        self.status, self.headers, self.sent_status = seen["status"], seen["headers"], seen["status"]
        if self.status in (302, 303):
            target = urljoin(path, self.headers["Location"])
            self.load("GET", target)
            self.sent_status = 303
            return
        self.path, self.page, self.edits = path, Page(text), {}

    def find(self, question):
        for box in self.page.all("fieldset"):
            legend = next(box.all("legend"), None)
            if legend and question in legend.text():
                return list(box.all("input"))
        return [n for n in self.page.all("input", "textarea") if question in self.page.label(n)][:1]

    def fill(self, question, *answers):
        controls = self.find(question)
        self.test.assertTrue(controls, f"{question} is not on the page: {self.page.text()[:300]}")
        name = controls[0].attrs["name"]
        if controls[0].attrs.get("type") in ("radio", "checkbox"):
            answers = [next(c for c in controls if a in self.page.label(c)) for a in answers]
            self.edits.update({c.attrs["name"]: [] for c in controls})
            for control in answers:
                self.edits[control.attrs["name"]] = self.edits[control.attrs["name"]] + [control.attrs["value"]]
        else:
            self.edits[name] = list(answers)
        return self

    def value(self, question):
        controls = self.find(question)
        if controls and controls[0].attrs.get("type") in ("radio", "checkbox"):
            return [self.page.label(c) for c in controls if "checked" in c.attrs]
        node = controls[0]
        return "".join(node.parts).removeprefix("\n") if node.tag == "textarea" else node.attrs.get("value", "")

    def buttons(self):
        return [n for n in self.page.all("button", "input") if n.inside("form") and
                (n.attrs.get("type", "submit") == "submit" if n.tag == "button" else n.attrs.get("type") == "submit")]

    def names(self):
        return [n.text() or n.attrs.get("value", "") for n in self.buttons()]

    def press(self, words):
        found = [n for n in self.buttons() if words in (n.text() or n.attrs.get("value", ""))]
        self.test.assertTrue(found, f"no button {words}: {self.page.text()[:300]}")
        node, form = found[0], found[0].inside("form")
        values = [pair for pair in fields(form) if pair[0] not in self.edits]
        values += [(name, value) for name, given in self.edits.items() for value in given]
        if node.attrs.get("name"):
            values.append((node.attrs["name"], node.attrs.get("value", "")))
        self.load("POST", urljoin(self.path, node.attrs.get("formaction") or form.attrs.get("action") or self.path), values)
        return self

    def shows(self, words):
        return words in self.page.text()


class Survey(unittest.TestCase):
    form = FORM

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.form_path, self.answers_path = Path(temp.name) / "form.json", Path(temp.name) / "answers.csv"
        self.use(self.form)

    def use(self, form):
        self.form_path.write_text(json.dumps(form), encoding="utf-8")
        self.app = make_app(self.form_path, self.answers_path)

    def visitor(self):
        return Visitor(self, self.app)

    def rows(self):
        if not self.answers_path.exists():
            return []
        with open(self.answers_path, encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file))

    def start(self, travel, people="2"):
        return self.visitor().fill("How did you travel?", travel).fill("How many people?", people).press("Next")


class Steps(Survey):
    def test_one_section_per_page(self):
        visitor = self.visitor()
        self.assertTrue(visitor.shows("Getting here"))
        self.assertFalse(visitor.find("What did you see?"))
        self.assertFalse([n for n in visitor.names() if "Back" in n])
        visitor = self.start("Car")
        self.assertEqual(visitor.status, 200)
        self.assertTrue(visitor.shows("Parking"))
        self.assertTrue(visitor.find("Where did you park?"))
        self.assertFalse(visitor.find("How did you travel?"))

    def test_next_checks_this_page_and_keeps_answers(self):
        visitor = self.visitor().fill("How many people?", "99").press("Next")
        self.assertEqual(visitor.status, 422)
        self.assertEqual(visitor.value("How many people?"), "99")
        alert = next(n for n in visitor.page.all() if n.attrs.get("role") == "alert")
        targets = [unquote(a.attrs["href"].partition("#")[2]) for a in alert.all("a") if "#" in a.attrs.get("href", "")]
        self.assertGreaterEqual(len({target for target in targets if visitor.page.by_id(target)}), 2)

    def test_back_keeps_wrong_and_missing_answers_without_complaint(self):
        visitor = self.start("Bus").fill("What did you see?", "Otters", "Owls").fill("Best moment?", "Line 1\n\"two\" <b>").press("Back")
        self.assertEqual(visitor.status, 200)
        self.assertEqual((visitor.value("How did you travel?"), visitor.value("How many people?")), (["Bus"], "2"))
        visitor.press("Next")
        self.assertEqual(visitor.value("What did you see?"), ["Otters", "Owls"])
        self.assertEqual(visitor.value("Best moment?").replace("\r", ""), "Line 1\n\"two\" <b>")

    def test_back_from_an_incomplete_page(self):
        visitor = self.start("Car").press("Back")
        self.assertEqual(visitor.status, 200)
        self.assertTrue(visitor.shows("Getting here"))
        self.assertFalse([n for n in visitor.page.all() if n.attrs.get("role") == "alert" and n.text()])

    def test_back_with_a_wrong_number_keeps_it_and_next_still_checks(self):
        form = {"title": "V", "sections": [{"title": "One", "questions": [ask("a", "First?")]},
                                          {"title": "Two", "questions": [ask("b", "Second?", "number", min=1, max=5)]}]}
        self.use(form)
        visitor = self.visitor().press("Next").fill("Second?", "77").press("Back")
        self.assertEqual(visitor.status, 200)
        visitor.press("Next")
        self.assertEqual(visitor.value("Second?"), "77")
        self.assertEqual(visitor.press("Next").status, 422)

    def test_enter_means_next(self):
        self.use({"title": "V", "sections": [{"title": "One", "questions": [ask("a", "First?")]}, {"title": "Two", "questions": [ask("b", "Second?")]}]})
        visitor = self.visitor().press("Next")
        field = visitor.find("Second?")[0]
        first = [n for n in visitor.buttons() if n.inside("form") is field.inside("form")][0]
        self.assertIn("Next", first.text() or first.attrs.get("value", ""))

    def test_two_visitors_do_not_mix(self):
        one, two = self.start("Bus", "1"), self.start("Car", "9")
        one.press("Next").press("Send")
        self.assertEqual([(r["travel"], r["people"]) for r in self.rows()], [("Bus", "1")])
        self.assertEqual(two.press("Back").value("How many people?"), "9")


class Review(Survey):
    def ready(self):
        return self.start("Bus", "007").fill("What did you see?", "Herons").fill("Best moment?", "").press("Next")

    def test_shows_what_was_asked(self):
        visitor = self.ready()
        for words in ("Check your answers", "How did you travel?", "Bus", "Herons", "Best moment?", "Not answered"):
            self.assertTrue(visitor.shows(words), words)
        for words in ("Where did you park?", "Was the car park full?", "Where were they?"):
            self.assertFalse(visitor.shows(words), words)

    def test_zero_is_an_answer(self):
        visitor = self.start("Bus", "0").fill("What did you see?", "Herons").fill("Best moment?", "ok").press("Next")
        self.assertTrue(visitor.shows("Check your answers"))
        self.assertFalse(visitor.shows("Not answered"))

    def test_nothing_saved_before_send(self):
        visitor = self.ready()
        self.assertEqual(self.rows(), [])
        self.assertEqual(visitor.press("Send").sent_status, 303)
        self.assertEqual(visitor.path, "/thanks")
        row = self.rows()[0]
        self.assertEqual(list(row), ["sent", "travel", "people", "place", "seen", "full", "best", "where"])
        self.assertEqual(list(row.values())[1:], ["Bus", "7", "", "Herons", "", "", ""])

    def test_text_is_escaped(self):
        visitor = self.start("Bus").fill("Best moment?", "<i>otter</i> & \"co\"").press("Next")
        self.assertTrue(visitor.shows("<i>otter</i> & \"co\""))
        visitor.press("Send")
        self.assertEqual(self.rows()[0]["best"], "<i>otter</i> & \"co\"")

    def test_sending_twice_counts_once(self):
        visitor = self.ready()
        page, path = visitor.page, visitor.path
        visitor.press("Send")
        visitor.page, visitor.path, visitor.edits = page, path, {}
        visitor.press("Send")
        self.assertEqual(len(self.rows()), 1)
        self.ready().press("Send")
        self.assertEqual(len(self.rows()), 2)

    def test_never_kept_by_the_browser(self):
        visitor = self.ready()
        self.assertEqual(visitor.headers.get("Cache-Control"), "no-store")
        self.assertNotIn("Herons", visitor.path)


class Conditions(Survey):
    def full_way(self):
        visitor = self.start("Car").fill("Where did you park?", "North").press("Next")
        visitor.fill("What did you see?", "Herons", "Otters").fill("Was the car park full?", "yes").press("Next")
        return visitor.fill("Where were they?", "pond").press("Next")

    def test_asked_when_the_answer_matches(self):
        self.full_way().press("Send")
        row = self.rows()[0]
        self.assertEqual((row["place"], row["full"], row["where"]), ("North", "yes", "pond"))

    def test_empty_sections_are_skipped_both_ways(self):
        visitor = self.start("Bus")
        self.assertTrue(visitor.find("What did you see?"))
        self.assertFalse(visitor.find("Was the car park full?"))
        self.assertTrue(visitor.press("Next").shows("Check your answers"))
        self.assertTrue(visitor.press("Back").find("What did you see?"))
        self.assertTrue(visitor.press("Back").find("How did you travel?"))

    def test_changing_an_answer_drops_everything_behind_it(self):
        visitor = self.full_way().press("Back").press("Back").press("Back").press("Back")
        visitor.fill("How did you travel?", "Bus").press("Next")
        self.assertFalse(visitor.find("Was the car park full?"))
        visitor.fill("What did you see?", "Herons").press("Next")
        self.assertTrue(visitor.shows("Check your answers"))
        self.assertFalse(visitor.shows("North"))
        self.assertEqual(visitor.press("Send").path, "/thanks")
        row = self.rows()[0]
        self.assertEqual((row["travel"], row["place"], row["full"], row["where"]), ("Bus", "", "", ""))

    def test_condition_must_name_an_earlier_section(self):
        for name in ("one", "two", "three", "nobody"):
            form = {"title": "V", "sections": [
                {"title": "A", "questions": [ask("zero", "Zero?")]},
                {"title": "B", "questions": [ask("one", "One?"), ask("two", "Two?", show_if={"question": name, "is": ["x"]})]},
                {"title": "C", "questions": [ask("three", "Three?")]}]}
            self.form_path.write_text(json.dumps(form))
            with self.assertRaises(FormError, msg=name):
                load_form(self.form_path)


class Other(Survey):
    def test_any_question_id_works(self):
        names = ["step", "page", "section", "back", "next", "action", "token", "send", "id", "draft"]
        self.use({"title": "V", "sections": [{"title": f"Part {n}", "questions": [ask(n, f"Question {i}?", required=True)]}
                                             for i, n in enumerate(names)]})
        visitor = self.visitor()
        for i in range(len(names)):
            visitor.fill(f"Question {i}?", f"answer {i}").press("Next")
        visitor.press("Send")
        self.assertEqual([self.rows()[0].get(name) for name in names], [f"answer {i}" for i in range(len(names))])

    def test_old_answers_file_and_report(self):
        self.answers_path.write_text("sent,travel,gone\n2024-01-01T10:00:00Z,Bus,x\n", encoding="utf-8")
        self.start("Bike").fill("Where did you park?", "South").press("Next").press("Next").press("Send")
        old, new = self.rows()
        self.assertEqual((old["travel"], old["gone"], old["place"], new["place"]), ("Bus", "x", "", "South"))
        run = subprocess.run([sys.executable, "-m", "survey.report", str(self.form_path), str(self.answers_path)],
                             capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertIn("  South: 1", run.stdout, run.stderr)

    def test_shipped_form_asks_drivers_where_they_parked(self):
        load_form(PROJECT / "forms" / "reserve.json")
        shipped = json.loads((PROJECT / "forms" / "reserve.json").read_text(encoding="utf-8"))
        found = [q for s in shipped["sections"] for q in s["questions"] if q["text"] == "Where did you park?"]
        self.assertEqual([q["show_if"] for q in found], [{"question": "travel", "is": ["Car"]}])
