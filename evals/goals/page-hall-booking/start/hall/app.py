import re
from http import HTTPStatus
from urllib.parse import parse_qs

from hall import pages, rules
from hall.calendar import calendar
from hall.store import Store, add

NAMES = ("room", "date", "start", "end", "name", "email")


class Reply(Exception):
    def __init__(self, status, body="", kind="text/html; charset=utf-8", headers=()):
        super().__init__(status)
        self.status, self.body, self.headers = status, body, [("Content-Type", kind), *headers]


def redirect(path):
    return Reply(303, headers=[("Location", path)])


def read_form(environ):
    size = int(environ.get("CONTENT_LENGTH") or 0)
    return parse_qs(environ["wsgi.input"].read(size).decode("utf-8", "replace"), keep_blank_values=True)


def one(form, name):
    return form.get(name, [""])[0].strip()


def find(store, number):
    booking = store.get(int(number))
    if booking is None:
        raise Reply(404, pages.problem("No such booking", "There is no booking with this number."))
    return booking


def index(store, method, environ):
    day = one(parse_qs(environ.get("QUERY_STRING", "")), "day")
    if day:
        if rules.read_date(day) is None:
            raise Reply(400, pages.problem("No such day", "Give the day as year-month-day."))
        return Reply(200, pages.day_list([b for b in store.all() if b["date"] == day],
                                         f"Bookings on {rules.show_date(day)}"))
    first = rules.today().isoformat()
    return Reply(200, pages.day_list([b for b in store.all() if b["date"] >= first], "Bookings"))


def book(store, method, environ):
    if method == "GET":
        return Reply(200, pages.booking_form(dict.fromkeys(NAMES, ""), {}))
    form = read_form(environ)
    values = {name: one(form, name) for name in NAMES}
    with store.changing() as data:
        errors = rules.check(values, store.all(), store.closed())
        if not errors:
            record = add(data, values)
    if errors:
        return Reply(422, pages.booking_form(values, errors))
    return redirect(f"/bookings/{record['id']}")


def show(store, method, environ, number):
    return Reply(200, pages.detail(find(store, number)))


def feed(store, method, environ):
    return Reply(200, calendar(store.all()), "text/calendar; charset=utf-8")


ROUTES = [
    (r"/", ("GET",), index),
    (r"/book", ("GET", "POST"), book),
    (r"/bookings/(\d{1,9})", ("GET",), show),
    (r"/calendar\.ics", ("GET",), feed),
]


def handle(store, environ):
    method, path = environ["REQUEST_METHOD"], environ.get("PATH_INFO", "/")
    for pattern, methods, view in ROUTES:
        match = re.fullmatch(pattern, path)
        if match and method in methods:
            return view(store, method, environ, *match.groups())
        if match:
            return Reply(405, pages.problem("Not possible", "This page can't do that."),
                         headers=[("Allow", ", ".join(methods))])
    return Reply(404, pages.problem("Page not found", "There is no page at this address."))


def make_app(folder):
    store = Store(folder)

    def app(environ, start_response):
        try:
            reply = handle(store, environ)
        except Reply as early:
            reply = early
        body = reply.body.encode("utf-8")
        start_response(f"{reply.status} {HTTPStatus(reply.status).phrase}",
                       [*reply.headers, ("Content-Length", str(len(body)))])
        return [body]
    return app
