import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, unquote, urlsplit

from . import answers
from .answers import Refused
from .cache import Cache
from .catalog import Catalog
from .pricing import is_moment, is_number

KNOWN = ("category", "currency")


def require(usable, name):
    if not usable:
        raise Refused(400, f"{name} can't be used")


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
        self.reply(problem.status, *answers.as_json({"error": str(problem)}), [("Cache-Control", "no-store")])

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

    def make(self, path, query, shop):
        catalog = self.server.catalog
        if path == "/prices":
            return answers.price_list(catalog, shop, query)
        if path == "/prices.csv":
            return answers.price_csv(catalog, shop, query)
        if path.startswith("/prices/"):
            return answers.one_price(catalog, shop, query, unquote(path[8:]))
        raise Refused(404, "no such address")

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/health":
            return self.reply(200, *answers.as_json({"status": "ok", "cached": len(self.server.cache)}))
        query = {k: v for k, v in parse_qsl(url.query) if k in KNOWN}
        try:
            shop = self.shop()
            state = self.server.catalog.state()
            key = (url.path, tuple(sorted(query.items())), shop and shop["id"], state)
            found = self.server.cache.get(key)
            outcome = "hit" if found else "miss"
            if not found:
                kind, body = self.make(url.path, query, shop)
                found = kind, body, '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
                if self.server.catalog.state() == state:
                    self.server.cache.put(key, found)
        except Refused as problem:
            return self.refuse(problem)
        kind, body, tag = found
        headers = [("ETag", tag), ("Cache-Control", "private, no-cache"), ("Vary", "X-Shop"), ("X-Cache", outcome)]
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
            promotion = {k: order[k] for k in ("sku", "percent", "from", "until")}
            require(is_number(promotion["percent"], most=100), "percent")
            require(is_moment(promotion["from"]), "from")
            require(is_moment(promotion["until"]), "until")
            self.server.catalog.add_promotion(promotion)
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
            catalog = self.server.catalog
            if part == "products" and name:
                fields = {k: v for k, v in fields.items() if k in ("name", "category", "price", "floor")}
                require(is_number(fields.get("price", 0)), "price")
                require(is_number(fields.get("floor") or 0), "floor")
                catalog.change("products", "sku", name, fields, ["price"])
            elif part == "shops" and name.strip():
                require(is_number(fields["discount"], most=100), "discount")
                catalog.change("shops", "id", name.strip(), {"discount": fields["discount"]})
            elif part == "rates" and name:
                require(is_number(fields["rate"]), "rate")
                catalog.set_rate(name, fields["rate"])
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
