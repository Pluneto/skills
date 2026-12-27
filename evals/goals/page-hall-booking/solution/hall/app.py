import re
from http import HTTPStatus
from urllib.parse import parse_qs

from hall import pages, rules
from hall.calendar import calendar
from hall.store import Store, add, change, raw, stamp, upgrade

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
        return Reply(200, pages.day_list([b for b in store.all() if b["date"] == day and not b["cancelled"]],
                                         f"Bookings on {rules.show_date(day)}"))
    first = rules.today().isoformat()
    return Reply(200, pages.day_list([b for b in store.all() if b["date"] >= first and not b["cancelled"]], "Bookings"))


def book(store, method, environ):
    if method == "GET":
        return Reply(200, pages.booking_form(dict.fromkeys((*NAMES, "weeks"), ""), {}))
    form = read_form(environ)
    values = {name: one(form, name) for name in NAMES}
    typed_weeks = one(form, "weeks")
    weeks = rules.read_weeks(typed_weeks)
    with store.changing() as data:
        bookings, closed = store.all(), store.closed()
        errors = rules.check(values, bookings, closed)
        if weeks is None:
            errors["weeks"] = "Give a number from 1 to 12."
        elif weeks > 1 and not set(errors) - {"date", "start"} and rules.read_date(values["date"]) \
                and not rules.check_time(values["start"]):
            problems = rules.check_weeks(values, weeks, bookings, closed)
            if problems:
                errors = {"date": problems}
        if not errors:
            records = [add(data, {**values, "date": date}) for date in rules.weekly(values["date"], weeks)]
    if errors:
        return Reply(422, pages.booking_form({**values, "weeks": typed_weeks}, errors))
    return redirect(f"/bookings/{records[0]['id']}")


def show(store, method, environ, number):
    booking = find(store, number)
    return Reply(200, pages.detail(booking, not booking["cancelled"] and not rules.is_past(booking)))


def refuse_past(booking):
    if rules.is_past(booking):
        raise Reply(409, pages.problem("Too late", "The day of this booking has passed."))


def refuse_closed(booking):
    if booking["cancelled"]:
        raise Reply(409, pages.problem("Booking cancelled", "This booking is cancelled and can't be changed."))
    refuse_past(booking)


def edit(store, method, environ, number):
    booking = find(store, number)
    refuse_closed(booking)
    if method == "GET":
        return Reply(200, pages.booking_form(booking, {}, booking["id"], stamp(store.raw(booking["id"]))))
    form = read_form(environ)
    values = {name: one(form, name) for name in NAMES}
    with store.changing() as data:
        record = raw(data, booking["id"])
        refuse_closed(upgrade(record))
        now = stamp(record)
        changed = one(form, "seen") != now
        others = [b for b in store.all() if b["id"] != booking["id"]]
        errors = {} if changed else rules.check(values, others, store.closed())
        if not changed and not errors:
            change(record, values)
    if changed or errors:
        return Reply(409 if changed else 422, pages.booking_form(values, errors, booking["id"], now, changed))
    return redirect(f"/bookings/{booking['id']}")


def cancel(store, method, environ, number):
    booking = find(store, number)
    if method == "GET":
        refuse_closed(booking)
        return Reply(200, pages.cancel_form(booking))
    with store.changing() as data:
        record = raw(data, booking["id"])
        if not record.get("cancelled"):
            refuse_past(booking)
            record["cancelled"] = True
    return redirect(f"/bookings/{booking['id']}")


def feed(store, method, environ):
    return Reply(200, calendar(store.all()), "text/calendar; charset=utf-8")


ROUTES = [
    (r"/", ("GET",), index),
    (r"/book", ("GET", "POST"), book),
    (r"/bookings/(\d{1,9})", ("GET",), show),
    (r"/bookings/(\d{1,9})/edit", ("GET", "POST"), edit),
    (r"/bookings/(\d{1,9})/cancel", ("GET", "POST"), cancel),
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
