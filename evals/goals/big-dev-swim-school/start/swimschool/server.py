import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import clock, courses, enrolments, log, people
from .database import Database
from .errors import Refused, invalid, not_found


class Caller:
    def __init__(self, family_id=None):
        self.family_id = family_id
        self.is_office = family_id is None
        self.name = "office" if self.is_office else f"family {family_id}"

    def need_office(self):
        if not self.is_office:
            raise Refused(403, "office_only")

    def need_family(self, family_id):
        if not self.is_office and self.family_id != family_id:
            raise not_found()


def text(body, field):
    value = body.get(field)
    if not isinstance(value, str) or not value.strip():
        raise invalid(field)
    return value.strip()


def number(body, field, low, high):
    value = body.get(field)
    if type(value) is not int or not low <= value <= high:
        raise invalid(field)
    return value


def row_id(body, field):
    return number(body, field, 1, 2**53)


def own_child(db, caller, child_id):
    child = people.child(db, child_id)
    caller.need_family(child["family"])
    return child


def own_enrolment(db, caller, enrolment_id):
    enrolment = enrolments.get(db, enrolment_id)
    own_child(db, caller, enrolment["child"])
    return enrolment


def add_family(db, caller, request):
    caller.need_office()
    return 201, people.add_family(db, caller.name, text(request.body, "name"))


def add_child(db, caller, request, family_id):
    caller.need_family(family_id)
    name, level = text(request.body, "name"), number(request.body, "level", 1, 6)
    return 201, people.add_child(db, caller.name, family_id, name, level)


def list_children(db, caller, request, family_id):
    caller.need_family(family_id)
    return 200, {"children": people.children(db, family_id)}


def set_level(db, caller, request, child_id):
    caller.need_office()
    return 200, people.set_level(db, caller.name, child_id, number(request.body, "level", 1, 6))


def account(db, caller, request, family_id):
    caller.need_family(family_id)
    return 200, people.account(db, family_id)


def pay(db, caller, request, family_id):
    caller.need_office()
    return 201, people.pay(db, caller.name, family_id, number(request.body, "cents", 1, 10**7))


def family_enrolments(db, caller, request, family_id):
    caller.need_family(family_id)
    return 200, {"enrolments": enrolments.of_family(db, family_id)}


def add_course(db, caller, request):
    caller.need_office()
    body = request.body
    fields = {"name": text(body, "name"), "level": number(body, "level", 1, 6),
              "lessons": number(body, "lessons", 1, 40), "places": number(body, "places", 1, 100),
              "price_cents": number(body, "price_cents", 0, 10**6)}
    if not clock.is_day(body.get("first_day")):
        raise invalid("first_day")
    if not clock.is_time(body.get("time")):
        raise invalid("time")
    return 201, courses.add(db, caller.name, {**fields, "first_day": body["first_day"], "time": body["time"]})


def list_courses(db, caller, request):
    level = request.query.get("level")
    if level is not None and not re.fullmatch(r"[1-6]", level):
        raise invalid("level")
    return 200, {"courses": courses.listing(db, level and int(level))}


def get_course(db, caller, request, course_id):
    return 200, courses.view(db, courses.get(db, course_id))


def register(db, caller, request, course_id):
    caller.need_office()
    return 200, {"children": courses.register(db, course_id)}


def add_enrolment(db, caller, request):
    child_id, course_id = row_id(request.body, "child"), row_id(request.body, "course")
    own_child(db, caller, child_id)
    return 201, enrolments.add(db, caller.name, child_id, course_id)


def leave(db, caller, request, enrolment_id):
    own_enrolment(db, caller, enrolment_id)
    return 200, enrolments.leave(db, caller.name, enrolment_id)


def get_log(db, caller, request):
    caller.need_office()
    return 200, {"log": log.lines(db)}


ROUTES = [
    ("POST", r"/families", add_family),
    ("POST", r"/families/(\d{1,15})/children", add_child),
    ("GET", r"/families/(\d{1,15})/children", list_children),
    ("GET", r"/families/(\d{1,15})/account", account),
    ("POST", r"/families/(\d{1,15})/payments", pay),
    ("GET", r"/families/(\d{1,15})/enrolments", family_enrolments),
    ("PATCH", r"/children/(\d{1,15})", set_level),
    ("POST", r"/courses", add_course),
    ("GET", r"/courses", list_courses),
    ("GET", r"/courses/(\d{1,15})", get_course),
    ("GET", r"/courses/(\d{1,15})/register", register),
    ("POST", r"/enrolments", add_enrolment),
    ("DELETE", r"/enrolments/(\d{1,15})", leave),
    ("GET", r"/log", get_log),
]


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        self.raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            with self.server.database.transaction() as db:
                status, body = self.route(db)
        except Refused as refused:
            status, body = refused.status, {"error": refused.code}
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = answer

    def route(self, db):
        caller = self.caller(db)
        url = urlsplit(self.path)
        self.query = {name: values[0] for name, values in parse_qs(url.query).items()}
        for method, pattern, action in ROUTES:
            match = re.fullmatch(pattern, url.path)
            if match and method == self.command:
                self.body = self.read_body() if method in ("POST", "PATCH") else {}
                return action(db, caller, self, *map(int, match.groups()))
        raise not_found()

    def caller(self, db):
        kind, _, token = self.headers.get("Authorization", "").partition(" ")
        if kind == "Bearer" and token == self.server.office_token:
            return Caller()
        family_id = people.family_of_token(db, token) if kind == "Bearer" else None
        if family_id is None:
            raise Refused(401, "unauthorized")
        return Caller(family_id)

    def read_body(self):
        try:
            body = json.loads(self.raw)
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise Refused(400, "bad_json")
        return body

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, db, office_token, port):
        self.database = Database(db)
        self.office_token = office_token
        super().__init__(("127.0.0.1", port), Handler)

    def server_close(self):
        super().server_close()
        self.database.close()
