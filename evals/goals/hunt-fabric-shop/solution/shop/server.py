import json
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import website
from .database import connect
from .errors import Refused
from .orders import cancel

STATUS = {"bad_request": 400, "bad_length": 400, "no_fabric": 404, "no_order": 404, "no_line": 404, "not_enough": 409, "not_reserved": 409}


class Handler(BaseHTTPRequestHandler):
    path_to_db = None

    def log_message(self, *args):
        pass

    def body(self):
        try:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        except ValueError:
            raise Refused("bad_request", "the body is not JSON") from None

    def route(self, db):
        match (self.command, *self.path.strip("/").split("/")):
            case ("GET", "fabrics"):
                return 200, website.fabrics(db)
            case ("POST", "orders"):
                return 201, website.order(db, self.body())
            case ("GET", "orders", number):
                return 200, website.show_order(db, number)
            case ("PATCH", "orders", number):
                return 200, website.change_order(db, number, self.body())
            case ("DELETE", "orders", number):
                cancel(db, number)
                return 204, None
        return 404, {"error": "not_found"}

    def answer(self):
        try:
            with closing(connect(self.path_to_db)) as db:
                status, found = self.route(db)
        except Refused as problem:
            status, found = STATUS[problem.code], {"error": problem.code, **problem.more}
        data = b"" if found is None else json.dumps(found).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = answer


def serve(path, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), type("ShopHandler", (Handler,), {"path_to_db": path}))
    print(f"listening on {server.server_port}", flush=True)
    server.serve_forever()
