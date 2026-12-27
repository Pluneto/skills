import json
import re
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import times
from .roller import Roller
from .store import NotFound, Store


class BadRequest(Exception):
    pass


def check(good):
    if not good:
        raise BadRequest


def whole_number(value, low):
    return type(value) is int and low <= value < 2**31


def checked_day(text):
    try:
        check(re.fullmatch(r"\d{4}-\d{2}-\d{2}", text))
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise BadRequest


def checked_reading(reading):
    check(isinstance(reading, dict) and whole_number(reading.get("seq"), 1) and whole_number(reading.get("count"), 0))
    try:
        return {"seq": reading["seq"], "count": reading["count"], "at": times.from_text(reading.get("at"))}
    except (TypeError, ValueError):
        raise BadRequest


def add_counter(store, body, query):
    check(isinstance(body.get("name"), str) and body["name"].strip() and isinstance(body.get("zone"), str))
    try:
        ZoneInfo(body["zone"])
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise BadRequest
    return 201, store.add_counter(body["name"], body["zone"])


def get_counter(store, body, query, counter_id):
    return 200, store.counter(int(counter_id))


def add_readings(store, body, query, counter_id):
    boot = body.get("boot")
    check(boot is None or isinstance(boot, str))
    check(isinstance(body.get("readings"), list))
    readings = [checked_reading(reading) for reading in body["readings"]]
    store.add_readings(int(counter_id), boot, readings)
    return 202, {"accepted": len(readings)}


def get_day(store, body, query, counter_id, day):
    hours = store.day(int(counter_id), checked_day(day))
    return 200, {"day": day, "hours": hours, "total": sum(hours.values())}


def get_total(store, body, query, counter_id):
    first, last = checked_day(query.get("from", "")), checked_day(query.get("to", ""))
    return 200, {"from": first, "to": last, "total": store.total(int(counter_id), first, last)}


ROUTES = [
    ("POST", r"/counters", add_counter),
    ("GET", r"/counters/(\d+)", get_counter),
    ("POST", r"/counters/(\d+)/readings", add_readings),
    ("GET", r"/counters/(\d+)/days/([^/]+)", get_day),
    ("GET", r"/counters/(\d+)/total", get_total),
]


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            status, body = self.route(raw)
        except NotFound:
            status, body = 404, {"error": "not_found"}
        except BadRequest:
            status, body = 400, {"error": "bad_request"}
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = answer

    def route(self, raw):
        url = urlsplit(self.path)
        for method, pattern, action in ROUTES:
            match = re.fullmatch(pattern, url.path)
            if match and method == self.command:
                body = {}
                if method == "POST":
                    try:
                        body = json.loads(raw)
                    except ValueError:
                        raise BadRequest
                    check(isinstance(body, dict))
                query = {name: values[0] for name, values in parse_qs(url.query).items()}
                return action(self.server.store, body, query, *match.groups())
        raise NotFound

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, db, port):
        self.store = Store(db)
        super().__init__(("127.0.0.1", port), Handler)
        self.roller = Roller(self.store)

    def server_close(self):
        super().server_close()
        self.roller.stop()
        self.store.close()
