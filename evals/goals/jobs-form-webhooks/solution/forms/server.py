import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .deliveries import Sender
from .store import NotFailed, NotFound, Store


class BadRequest(Exception):
    pass


def check(good):
    if not good:
        raise BadRequest


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def is_url(value):
    if not is_text(value):
        return False
    try:
        url = urlsplit(value)
        return url.scheme in ("http", "https") and bool(url.hostname) and url.port != 0
    except ValueError:
        return False


def hook_json(hook):
    return {"id": hook["id"], "form_id": hook["form_id"], "url": hook["url"], "active": bool(hook["active"])}


def add_form(store, body):
    fields = body.get("fields")
    check(is_text(body.get("name")) and isinstance(fields, list) and fields)
    for field in fields:
        check(isinstance(field, dict) and is_text(field.get("name")) and isinstance(field.get("private", False), bool))
    return 201, store.add_form(body["name"], [{"name": field["name"], "private": field.get("private", False)}
                                              for field in fields])


def add_submission(store, body, form_id):
    form = store.form(form_id)
    values = body.get("values")
    names = {field["name"] for field in form["fields"]}
    check(isinstance(values, dict) and set(values) <= names and all(isinstance(v, str) for v in values.values()))
    submission = store.add_submission(form_id, values)
    return 201, {"id": submission["id"], "form_id": form_id}


def get_submission(store, body, submission_id):
    return 200, store.submission(submission_id)


def erase_submission(store, body, submission_id):
    store.erase_submission(submission_id)
    return 204, None


def add_hook(store, body, form_id):
    check(is_url(body.get("url")) and is_text(body.get("secret")))
    return 201, hook_json(store.add_hook(form_id, body["url"], body["secret"]))


def get_hook(store, body, hook_id):
    return 200, hook_json(store.hook(hook_id))


def change_hook(store, body, hook_id):
    check("url" not in body or is_url(body["url"]))
    check("secret" not in body or is_text(body["secret"]))
    check(isinstance(body.get("active", True), bool))
    changes = {name: body[name] for name in ("url", "secret", "active") if name in body}
    return 200, hook_json(store.change_hook(hook_id, changes))


def list_deliveries(store, body, hook_id):
    return 200, {"deliveries": store.deliveries(hook_id)}


def retry_delivery(store, body, delivery_id):
    store.retry_delivery(delivery_id)
    return 202, {"id": delivery_id, "status": "waiting"}


ROUTES = [
    ("POST", r"/forms", add_form),
    ("POST", r"/forms/(\d+)/submissions", add_submission),
    ("GET", r"/submissions/(\d+)", get_submission),
    ("DELETE", r"/submissions/(\d+)", erase_submission),
    ("POST", r"/forms/(\d+)/hooks", add_hook),
    ("GET", r"/hooks/(\d+)", get_hook),
    ("PATCH", r"/hooks/(\d+)", change_hook),
    ("GET", r"/hooks/(\d+)/deliveries", list_deliveries),
    ("POST", r"/deliveries/(\d+)/retry", retry_delivery),
]
NEEDS_BODY = {add_form, add_submission, add_hook, change_hook}


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            status, body = self.route(raw)
        except NotFound:
            status, body = 404, {"error": "not_found"}
        except NotFailed:
            status, body = 409, {"error": "not_failed"}
        except BadRequest:
            status, body = 400, {"error": "bad_request"}
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def route(self, raw):
        for method, pattern, action in ROUTES:
            match = re.fullmatch(pattern, self.path)
            if match and method == self.command:
                body = {}
                if action in NEEDS_BODY:
                    try:
                        body = json.loads(raw)
                    except ValueError:
                        body = None
                    check(isinstance(body, dict))
                return action(self.server.store, body, *map(int, match.groups()))
        raise NotFound

    do_GET = do_POST = do_PATCH = do_DELETE = answer

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, db, port):
        self.store = Store(db)
        super().__init__(("127.0.0.1", port), Handler)
        self.sender = Sender(self.store)

    def server_close(self):
        super().server_close()
        self.sender.stop()
        self.store.close()
