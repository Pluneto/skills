import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

from .ads import ORDER, Ads
from .walks import BadCursor, CursorExpired, Walks

FILTERS = ("category", "q", "sort")


class Problem(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


def number(text, low, high):
    if not re.fullmatch(r"[0-9]{1,9}", text) or not low <= int(text) <= high:
        raise Problem(400, "bad_request")
    return int(text)


def ad_fields(body):
    for field in ("seller", "title", "category"):
        if field in body and (not isinstance(body[field], str) or not body[field].strip()):
            raise Problem(400, "bad_request")
    if "text" in body and not isinstance(body["text"], str):
        raise Problem(400, "bad_request")
    if "price_cents" in body and (type(body["price_cents"]) is not int or not 0 <= body["price_cents"] <= 10**9):
        raise Problem(400, "bad_request")
    return {field: body[field] for field in ("seller", "title", "text", "category", "price_cents") if field in body}


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        self.next_url = None
        self.raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            status, body = self.route()
        except Problem as problem:
            status, body = problem.status, {"error": problem.code}
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        if self.next_url:
            self.send_header("Link", f'<{self.next_url}>; rel="next"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = answer

    def body(self):
        try:
            body = json.loads(self.raw)
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise Problem(400, "bad_request")
        return ad_fields(body)

    def route(self):
        ads = self.server.ads
        url = urlsplit(self.path)
        if url.path == "/ads" and self.command == "GET":
            return self.listing(url)
        if url.path == "/ads" and self.command == "POST":
            body = {"text": "", **self.body()}
            if len(body) < 5:
                raise Problem(400, "bad_request")
            return 201, ads.add(body)
        match = re.fullmatch(r"/sellers/([^/]+)/ads", url.path)
        if match and self.command == "GET":
            return self.listing(url, seller=unquote(match[1]))
        match = re.fullmatch(r"/ads/(\d{1,18})(/bump)?", url.path)
        if match:
            ad_id, bump = int(match[1]), match[2]
            if bump and self.command == "POST":
                return self.found(ads.bump(ad_id))
            if not bump and self.command == "GET":
                return self.found(ads.get(ad_id))
            if not bump and self.command == "PATCH":
                changes = self.body()
                changes.pop("seller", None)
                return self.found(ads.change(ad_id, changes))
            if not bump and self.command == "DELETE" and ads.withdraw(ad_id):
                return 204, None
        raise Problem(404, "not_found")

    def found(self, ad):
        if ad is None:
            raise Problem(404, "not_found")
        return 200, ad

    def listing(self, url, seller=None):
        query = dict(parse_qsl(url.query))
        filters = {name: query[name] for name in FILTERS if name in query}
        if filters.get("sort", "newest") not in ORDER:
            raise Problem(400, "bad_request")
        given = dict(parse_qsl(url.query, keep_blank_values=True))
        if "limit" in given or "cursor" in given:
            if "page" in given or "per_page" in given:
                raise Problem(400, "bad_request")
            return self.walk(url, {**filters, "seller": seller}, given)
        page = number(query.get("page", "1"), 1, 10**6)
        per_page = number(query.get("per_page", "20"), 1, 100)
        found = self.server.ads.live(seller, **filters)
        return 200, {"items": found[(page - 1) * per_page:page * per_page], "page": page, "total": len(found)}

    def walk(self, url, listing, query):
        limit = number(query.get("limit", "20"), 1, 100)
        try:
            items, cursor = self.server.walks.page(listing, limit, query.get("cursor"))
        except BadCursor:
            raise Problem(400, "bad_cursor")
        except CursorExpired:
            raise Problem(410, "cursor_expired")
        if cursor:
            self.next_url = f"{url.path}?{urlencode({**query, 'cursor': cursor})}"
        return 200, {"items": items, "next_cursor": cursor}

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, db, port):
        self.ads = Ads(db)
        self.walks = Walks(self.ads)
        super().__init__(("127.0.0.1", port), Handler)

    def server_close(self):
        super().server_close()
        self.ads.close()
