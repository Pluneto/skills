import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import clock
from .store import Refused, Store

ORDER_FIELDS = ("id", "show_id", "email", "quantity", "total_cents", "status")
HOLD_FIELDS = ("id", "show_id", "email", "quantity")


def whole_number(value, code, low=1, high=10000):
    if type(value) is not int or not low <= value <= high:
        raise Refused(422, code)
    return value


def email_of(body):
    email = body.get("email")
    if not isinstance(email, str):
        raise Refused(422, "invalid_email")
    email = email.strip().lower()
    name, at, host = email.partition("@")
    if not name or not at or not host:
        raise Refused(422, "invalid_email")
    return email


def show_json(show):
    return {**show, "starts_at": clock.to_text(show["starts_at"])}


def order_json(order):
    return {field: order[field] for field in ORDER_FIELDS}


def create_show(store, body):
    title = body.get("title")
    if not isinstance(title, str) or not title.strip():
        raise Refused(422, "invalid_title")
    try:
        starts_at = clock.from_text(body.get("starts_at"))
    except (TypeError, ValueError):
        raise Refused(422, "invalid_starts_at")
    capacity = whole_number(body.get("capacity"), "invalid_capacity")
    price = whole_number(body.get("price_cents"), "invalid_price", 0, 1000000)
    return 201, show_json(store.add_show(title.strip(), starts_at, capacity, price))


def list_shows(store, body):
    return 200, {"shows": [show_json(show) for show in store.shows()]}


def get_show(store, body, show_id):
    return 200, show_json(store.show(show_id))


def change_show(store, body, show_id):
    changes = {}
    if "capacity" in body:
        changes["capacity"] = whole_number(body["capacity"], "invalid_capacity")
    if "price_cents" in body:
        changes["price_cents"] = whole_number(body["price_cents"], "invalid_price", 0, 1000000)
    return 200, show_json(store.change_show(show_id, **changes))


def doorlist(store, body, show_id):
    return 200, {"doorlist": store.doorlist(show_id)}


def create_order(store, body, show_id):
    email = email_of(body)
    quantity = whole_number(body.get("quantity"), "invalid_quantity")
    return 201, order_json(store.add_order(show_id, email, quantity))


def get_order(store, body, order_id):
    return 200, order_json(store.order(order_id))


def cancel_order(store, body, order_id):
    return 200, order_json(store.cancel_order(order_id))


def create_hold(store, body, show_id):
    email = email_of(body)
    quantity = whole_number(body.get("quantity"), "invalid_quantity")
    hold = store.add_hold(show_id, email, quantity)
    return 201, {**{field: hold[field] for field in HOLD_FIELDS},
                 "expires_at": clock.to_text(hold["expires_at"]), "status": "held"}


def confirm_hold(store, body, hold_id):
    new, order = store.confirm_hold(hold_id)
    return 201 if new else 200, order_json(order)


def release_hold(store, body, hold_id):
    store.release_hold(hold_id)
    return 204, None


ROUTES = [
    ("POST", r"/shows", create_show),
    ("GET", r"/shows", list_shows),
    ("GET", r"/shows/(\d+)", get_show),
    ("PATCH", r"/shows/(\d+)", change_show),
    ("GET", r"/shows/(\d+)/doorlist", doorlist),
    ("POST", r"/shows/(\d+)/orders", create_order),
    ("POST", r"/shows/(\d+)/holds", create_hold),
    ("POST", r"/holds/(\d+)/confirm", confirm_hold),
    ("DELETE", r"/holds/(\d+)", release_hold),
    ("GET", r"/orders/(\d+)", get_order),
    ("DELETE", r"/orders/(\d+)", cancel_order),
]
NEEDS_BODY = {create_show, change_show, create_order, create_hold}


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        try:
            status, body = self.route(raw)
        except Refused as refused:
            status, body = refused.status, {"error": refused.code}
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def route(self, raw):
        path = self.path.partition("?")[0]
        for method, pattern, action in ROUTES:
            match = re.fullmatch(pattern, path)
            if match and method == self.command:
                body = {}
                if action in NEEDS_BODY:
                    try:
                        body = json.loads(raw)
                    except ValueError:
                        body = None
                    if not isinstance(body, dict):
                        raise Refused(400, "bad_json")
                return action(self.server.store, body, *map(int, match.groups()))
        raise Refused(404, "not_found")

    do_GET = do_POST = do_PATCH = do_DELETE = answer

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, db, port):
        self.store = Store(db)
        super().__init__(("127.0.0.1", port), Handler)
