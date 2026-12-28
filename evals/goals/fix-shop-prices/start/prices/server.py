import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, unquote, urlsplit

from . import answers
from .answers import Refused
from .cache import Cache
from .catalog import Catalog

KNOWN = ("category", "currency")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, status, kind, body, headers=()):
        self.send_response(status)
        if status != 304:
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        if status != 304:
            self.wfile.write(body)

    def refuse(self, problem):
        self.reply(problem.status, *answers.as_json({"error": str(problem)}))

    def shop(self):
        name = self.headers.get("X-Shop")
        if name is None:
            return None
        shop = self.server.catalog.shop(name)
        if shop is None:
            raise Refused(403, "unknown shop")
        return shop

    def body(self):
        try:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        except ValueError:
            raise Refused(400, "the body is not JSON") from None

    def make(self, path, query):
        catalog = self.server.catalog
        if path == "/prices":
            return answers.price_list(catalog, self.shop(), query)
        if path == "/prices.csv":
            return answers.price_csv(catalog, self.shop(), query)
        if path.startswith("/prices/"):
            return answers.one_price(catalog, self.shop(), query, unquote(path[8:]))
        raise Refused(404, "no such address")

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/health":
            return self.reply(200, *answers.as_json({"status": "ok", "cached": len(self.server.cache)}))
        query = {k: v for k, v in parse_qsl(url.query) if k in KNOWN}
        key = (url.path, tuple(sorted(query.items())))
        found = self.server.cache.get(key)
        state = "hit" if found else "miss"
        if not found:
            try:
                kind, body = self.make(url.path, query)
            except Refused as problem:
                return self.refuse(problem)
            source = f"{self.server.catalog.revision} {key}"
            found = kind, body, '"' + hashlib.sha256(source.encode()).hexdigest()[:20] + '"'
            self.server.cache.put(key, found)
        kind, body, tag = found
        headers = [("ETag", tag), ("Cache-Control", "public, max-age=60"), ("X-Cache", state)]
        sent = [t.strip().removeprefix("W/") for t in self.headers.get("If-None-Match", "").split(",")]
        self.reply(304 if tag in sent or "*" in sent else 200, kind, body, headers)

    def do_POST(self):
        try:
            order = self.body()
            path = urlsplit(self.path).path
            if path == "/quote":
                return self.reply(200, *answers.quote(self.server.catalog, self.shop(), order))
            if path != "/promotions":
                raise Refused(404, "no such address")
            self.server.catalog.add_promotion({k: order[k] for k in ("sku", "percent", "from", "until")})
            self.server.cache.drop("/prices/" + order["sku"])
            self.reply(200, *answers.as_json({"ok": True}))
        except KeyError as missing:
            self.refuse(Refused(400, f"{missing} is missing"))
        except Refused as problem:
            self.refuse(problem)

    def do_PUT(self):
        try:
            fields = self.body()
            _, part, name = (urlsplit(self.path).path.split("/", 2) + ["", ""])[:3]
            name = unquote(name)
            catalog, cache = self.server.catalog, self.server.cache
            if part == "products" and name:
                catalog.change("products", "sku", name,
                               {k: v for k, v in fields.items() if k in ("name", "category", "price", "floor")})
                cache.drop("/prices/" + name)
            elif part == "shops" and name:
                catalog.change("shops", "id", name, {"discount": fields["discount"]})
            elif part == "rates" and name:
                catalog.set_rate(name, fields["rate"])
                cache.drop("/")
            else:
                raise Refused(404, "no such address")
            self.reply(200, *answers.as_json({"ok": True}))
        except KeyError as missing:
            self.refuse(Refused(400, f"{missing} is missing"))
        except Refused as problem:
            self.refuse(problem)


def build(port, data):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.catalog = Catalog(data)
    server.cache = Cache()
    return server
