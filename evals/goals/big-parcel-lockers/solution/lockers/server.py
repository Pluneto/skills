import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import parcels
from .parcels import Refused


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, status, answer):
        body = json.dumps(answer, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        try:
            sent = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            raise Refused(400, "bad JSON") from None
        if not isinstance(sent, dict):
            raise Refused(400, "bad JSON")
        return sent

    def answer(self, work):
        try:
            self.reply(*work())
        except Refused as problem:
            self.reply(problem.status, problem.answer)

    def do_GET(self):
        self.answer(self.read)

    def do_POST(self):
        self.answer(self.change)

    def read(self):
        store = self.server.store.fresh()
        url = urlsplit(self.path)
        asked = {name: values[-1] for name, values in parse_qs(url.query).items()}
        parts = url.path.strip("/").split("/")
        if parts == ["parcels"]:
            return 200, {"parcels": parcels.find(store, asked.get("state"), asked.get("code"))}
        if len(parts) == 2 and parts[0] == "parcels" and parts[1].isdigit():
            return 200, parcels.one(store, int(parts[1]))
        if parts == ["lockers"]:
            return 200, {"lockers": parcels.wall(store)}
        raise Refused(404, "no such address")

    def change(self):
        sent = self.body()
        with self.server.store.changing() as store:
            return self.change_in(store, sent)

    def change_in(self, store, sent):
        parts = urlsplit(self.path).path.strip("/").split("/")
        if parts == ["parcels"]:
            return 201, parcels.drop_off(store, sent.get("size"), sent.get("name"), sent.get("phone"))
        if parts == ["open"]:
            return 200, parcels.open_door(store, sent.get("code"), sent.get("paid"))
        if len(parts) == 3 and parts[0] == "lockers" and parts[1].isdigit() and parts[2] == "empty":
            return 200, parcels.empty(store, int(parts[1]))
        if len(parts) == 3 and parts[0] == "parcels" and parts[1].isdigit() and parts[2] == "code":
            return 200, parcels.renew_code(store, int(parts[1]))
        if len(parts) == 3 and parts[0] == "parcels" and parts[1].isdigit() and parts[2] == "extend":
            return 200, parcels.extend(store, int(parts[1]), sent.get("days"))
        raise Refused(404, "no such address")


def build(store, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.store = store
    return server
