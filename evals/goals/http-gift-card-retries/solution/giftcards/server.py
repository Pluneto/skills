import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from .ledger import InsufficientBalance, KeyReused, Ledger, UnknownCard


class Problem(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


def amount_of(body):
    amount = body.get("amount_cents")
    if type(amount) is not int or not 1 <= amount <= 100000:
        raise Problem(422, "invalid_amount")
    return amount


def text_of(body, field):
    if not isinstance(body.get(field), str):
        raise Problem(422, f"invalid_{field}")
    return body[field]


def checked_key(key):
    if not isinstance(key, str) or not re.fullmatch(r"[!-~]{1,64}", key):
        raise Problem(400, "bad_key")
    return key


def key_of(headers, body):
    if "Idempotency-Key" in headers:
        return checked_key(headers["Idempotency-Key"])
    if body.get("request_id", "") == "":
        return None
    return checked_key(body["request_id"])


def meaning_of(path, body):
    return json.dumps([path, {name: value for name, value in body.items() if name != "request_id"}], sort_keys=True)


def issue(ledger, shop, body):
    return 201, ledger.issue(shop, amount_of(body))


def topup(ledger, shop, body, code):
    return 200, ledger.topup(shop, code, amount_of(body))


def redeem(ledger, shop, body, code):
    return 200, ledger.redeem(shop, code, amount_of(body))


def transfer(ledger, shop, body):
    return 200, ledger.transfer(shop, text_of(body, "from"), text_of(body, "to"), amount_of(body))


def card(ledger, shop, query, code):
    return 200, ledger.card(code)


def entries(ledger, shop, query, code):
    return 200, {"entries": ledger.entries(code)}


def report(ledger, shop, query):
    day = query.get("day", [""])[0]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise Problem(422, "invalid_day")
    return 200, ledger.report(shop, day)


def kept_request(ledger, shop, query, key):
    kept = ledger.kept_answer(shop, unquote(key))
    if kept is None:
        raise Problem(404, "not_found")
    return 200, kept


ROUTES = [
    ("POST", r"/cards", issue),
    ("POST", r"/cards/([^/]+)/topup", topup),
    ("POST", r"/cards/([^/]+)/redeem", redeem),
    ("POST", r"/transfers", transfer),
    ("GET", r"/cards/([^/]+)", card),
    ("GET", r"/cards/([^/]+)/entries", entries),
    ("GET", r"/report", report),
    ("GET", r"/requests/([^/]+)", kept_request),
]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.answer(lambda query: query)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.answer(lambda query: self.body_of(raw))

    def body_of(self, raw):
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise Problem(400, "bad_json")
        return body

    def answer(self, read):
        try:
            status, body, replay = self.route(read)
        except Problem as problem:
            status, body, replay = problem.status, {"error": problem.code}, False
        except UnknownCard:
            status, body, replay = 404, {"error": "not_found"}, False
        except KeyReused:
            status, body, replay = 422, {"error": "key_reused"}, False
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if replay:
            self.send_header("Idempotent-Replay", "true")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def route(self, read):
        kind, _, secret = self.headers.get("Authorization", "").partition(" ")
        shop = self.server.shops.get(secret) if kind == "Bearer" else None
        if shop is None:
            raise Problem(401, "unauthorized")
        url = urlsplit(self.path)
        for method, pattern, action in ROUTES:
            match = re.fullmatch(pattern, url.path)
            if match and method == self.command:
                given = read(parse_qs(url.query))
                return self.perform(shop, url.path, given, lambda: action(self.server.ledger, shop, given,
                                                                          *match.groups()))
        raise Problem(404, "not_found")

    def perform(self, shop, path, given, action):
        def attempt():
            try:
                return action()
            except InsufficientBalance:
                return 409, {"error": "insufficient_balance"}

        key = key_of(self.headers, given) if self.command == "POST" else None
        if key is None:
            return *attempt(), False
        return self.server.ledger.once(shop, key, meaning_of(path, given), attempt)

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, db, shops, port):
        self.ledger = Ledger(db)
        self.shops = shops
        super().__init__(("127.0.0.1", port), Handler)

    def server_close(self):
        super().server_close()
        self.ledger.close()
