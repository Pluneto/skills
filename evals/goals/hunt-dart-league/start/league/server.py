import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from league import LeagueError, Unknown, clock


def season_from(query):
    text = query.get("season", [""])[0]
    if not re.fullmatch(r"[0-9]{4}", text):
        raise LeagueError("season must be a year such as 2026")
    return int(text)


def answer(service, method, address, body):
    parts = urlsplit(address)
    query, path = parse_qs(parts.query), [unquote(part) for part in parts.path.strip("/").split("/")]
    if method == "GET" and path in (["table"], ["players"]):
        season = season_from(query)
        rows = service.table(season) if path == ["table"] else service.players(season)
        return 200, {"season": season, "rows" if path == ["table"] else "players": rows}, service.version(season)
    if method == "GET" and len(path) == 2 and path[0] == "days":
        day = clock.read_day(path[1])
        return 200, {"day": day.isoformat(), "matches": service.day(day)}, None
    if method == "POST" and path == ["matches"]:
        return 201, service.report(body), None
    if len(path) == 2 and path[0] == "matches":
        if method == "GET":
            return 200, service.match(path[1]), None
        if method == "PUT":
            return 200, service.correct(path[1], body), None
        if method == "DELETE":
            service.delete(path[1])
            return 204, None, None
    if method == "PUT" and len(path) == 2 and path[0] == "teams":
        return 200, service.rename(path[1], body), None
    raise Unknown(f"there is no {method} {parts.path}")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    service = None

    def handle_any(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            try:
                body = json.loads(raw) if raw else None
            except ValueError:
                raise LeagueError("this is not JSON") from None
            status, data, version = answer(self.service, self.command, self.path, body)
        except LeagueError as error:
            status, data, version = error.status, {"error": str(error)}, None
        if version and self.headers.get("If-None-Match") == f'"{version}"':
            status, data = 304, None
        self.reply(status, data, version)

    do_GET = do_POST = do_PUT = do_DELETE = handle_any

    def reply(self, status, data, version):
        text = b"" if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        if version:
            self.send_header("ETag", f'"{version}"')
        if data is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        if status not in (204, 304):
            self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def log_message(self, *args):
        pass


def serve(service, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), type("LeagueHandler", (Handler,), {"service": service}))
    print(f"listening on http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
