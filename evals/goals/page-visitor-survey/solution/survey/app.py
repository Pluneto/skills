import secrets
import threading
from http import HTTPStatus
from urllib.parse import parse_qs

from survey import answers, pages
from survey.form import asked, check, load_form, questions, read_answer, stored


def read_post(environ):
    size = int(environ.get("CONTENT_LENGTH") or 0)
    return parse_qs(environ["wsgi.input"].read(size).decode("utf-8", "replace"), keep_blank_values=True)


class Survey:
    def __init__(self, form, answers_path):
        self.form, self.answers_path = form, answers_path
        self.sent, self.lock = set(), threading.Lock()

    def shown(self, place, given):
        now = asked(self.form, given)
        return [q for q in self.form["sections"][place]["questions"] if q["id"] in now]

    def neighbour(self, place, step, given):
        place += step
        while 0 <= place < len(self.form["sections"]) and not self.shown(place, given):
            place += step
        return place

    def step(self, place, ticket, given, errors=None):
        section = self.form["sections"][place]
        text = pages.step(self.form, section, place, ticket, self.shown(place, given), given, errors or {},
                          self.neighbour(place, -1, given) >= 0)
        return (422 if errors else 200), text, []

    def errors(self, place, given):
        return {q["id"]: problem for q in self.shown(place, given) if (problem := check(q, given[q["id"]]))}

    def move(self, place, step, ticket, given):
        target = self.neighbour(place, step, given)
        if target < 0:
            target = self.neighbour(-1, 1, given)
        if target >= len(self.form["sections"]):
            return 200, pages.review(self.form, asked(self.form, given), len(self.form["sections"]), ticket, given), []
        return self.step(target, ticket, given)

    def send(self, ticket, given):
        for place in range(len(self.form["sections"])):
            errors = self.errors(place, given)
            if errors:
                return self.step(place, ticket, given, errors)
        now = asked(self.form, given)
        with self.lock:
            if ticket not in self.sent:
                answers.append(self.answers_path, {q["id"]: stored(q, given[q["id"]]) if q["id"] in now else ""
                                                   for q in questions(self.form)})
                self.sent.add(ticket)
        return 303, "", [("Location", "/thanks")]

    def handle(self, environ):
        path, method = environ.get("PATH_INFO") or "/", environ["REQUEST_METHOD"]
        if path == "/thanks":
            return 200, pages.thanks(self.form), []
        if path != "/":
            return 404, pages.missing(), []
        post = read_post(environ) if method == "POST" else {}
        given = {q["id"]: read_answer(q, post.get(pages.PREFIX + q["id"], [])) for q in questions(self.form)}
        ticket = post.get("ticket", [""])[0] or secrets.token_hex(16)
        at, last = post.get("at", [""])[0], len(self.form["sections"])
        place = int(at) if at in {str(n) for n in range(last + 1)} else -1
        go = post.get("go", ["next"])[0]
        if place < 0:
            return self.move(-1, 1, ticket, given)
        if go == "back":
            return self.move(place, -1, ticket, given)
        if place == last:
            return self.send(ticket, given)
        errors = self.errors(place, given)
        return self.step(place, ticket, given, errors) if errors else self.move(place, 1, ticket, given)


def make_app(form_path, answers_path):
    survey = Survey(load_form(form_path), answers_path)

    def app(environ, start_response):
        status, text, headers = survey.handle(environ)
        body = text.encode("utf-8")
        start_response(f"{status} {HTTPStatus(status).phrase}",
                       [("Content-Type", "text/html; charset=utf-8"), ("Cache-Control", "no-store"),
                        ("Content-Length", str(len(body))), *headers])
        return [body]
    return app
