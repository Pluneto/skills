import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import clock, towns
from .usage import OverLimit, TooLarge, Usage


class Problem(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.answer({"/health": self.health, "/lookup": self.lookup, "/usage": self.usage})

    def do_POST(self):
        self.raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.answer({"/batch": self.batch})

    def answer(self, actions):
        url = urlsplit(self.path)
        self.query = {name: values[0] for name, values in parse_qs(url.query).items()}
        self.limited = None
        self.extra = {}
        try:
            if url.path not in actions:
                raise Problem(404, "not_found")
            status, body = actions[url.path]()
        except Problem as problem:
            status, body = problem.status, {"error": problem.code}
        if self.limited:
            self.add_limit_headers(self.limited)
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for name, value in self.extra.items():
            self.send_header(name, str(value))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def customer(self):
        name = self.server.customers.find(self.headers.get("X-Key"))
        if name is None:
            raise Problem(401, "unknown_key")
        return name

    def add_limit_headers(self, customer):
        per_minute, per_day = self.server.customers.limits(customer)
        if per_minute is not None:
            self.extra["RateLimit-Limit"] = per_minute
            self.extra["RateLimit-Remaining"] = self.server.usage.remaining(customer, per_minute, per_day)

    def bill(self, customer, lookups):
        try:
            self.server.usage.add(customer, lookups, *self.server.customers.limits(customer))
        except TooLarge:
            raise Problem(422, "batch_too_large")
        except OverLimit as over:
            self.extra["Retry-After"] = over.wait
            raise Problem(429, over.code)

    def postcode(self, text):
        postcode = towns.normal(text)
        if postcode is None:
            raise Problem(400, "bad_postcode")
        return postcode

    def health(self):
        return 200, {"ok": True}

    def lookup(self):
        customer = self.limited = self.customer()
        postcode = self.postcode(self.query.get("postcode"))
        self.bill(customer, 1)
        town = towns.town(postcode)
        if town is None:
            raise Problem(404, "unknown_postcode")
        return 200, {"postcode": postcode, "town": town}

    def batch(self):
        customer = self.limited = self.customer()
        try:
            asked = json.loads(self.raw)["postcodes"]
        except (ValueError, KeyError, TypeError):
            raise Problem(400, "bad_request")
        if not isinstance(asked, list) or not 1 <= len(asked) <= 100:
            raise Problem(400, "bad_request")
        postcodes = {self.postcode(text) for text in asked}
        self.bill(customer, len(postcodes))
        return 200, {"towns": {postcode: towns.town(postcode) for postcode in sorted(postcodes)}}

    def usage(self):
        customer = self.customer()
        day = self.query.get("day") or clock.billing_day(clock.now())
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            raise Problem(400, "bad_request")
        return 200, {"day": day, "customer": customer, "lookups": self.server.usage.on(customer, day)}

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, db, customers, port):
        self.usage = Usage(db)
        self.customers = customers
        super().__init__(("127.0.0.1", port), Handler)

    def server_close(self):
        super().server_close()
        self.usage.close()
