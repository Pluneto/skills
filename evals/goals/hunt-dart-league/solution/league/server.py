import hashlib
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from league import Conflict, LeagueError, Unknown, clock


def season_from(query):
    text = query.get("season", [""])[0]
    if not re.fullmatch(r"[0-9]{4}", text):
        raise LeagueError("season must be a year such as 2026")
    return int(text)


def until_from(query):
    try:
        return clock.read_day(query.get("until", [""])[0])
    except LeagueError:
        raise LeagueError("until must be a day such as 2026-03-08") from None


def as_csv(rows):
    lines = ["place;team;matches;points;legs;average"]
    for row in rows:
        average = f"{row['average']:.2f}".replace(".", ",")
        lines.append(f"{row['rank']};{row['name']};{row['played']};{row['points']};{row['legs']};{average}")
    return "".join(f"{line}\n" for line in lines)


class Sheet(str):
    name = ""


def answer(service, method, address, body):
    parts = urlsplit(address)
    query, path = parse_qs(parts.query, keep_blank_values=True), [unquote(part) for part in parts.path.strip("/").split("/")]
    if method == "GET" and path in (["table"], ["players"]):
        season = season_from(query)
        if path == ["players"]:
            return 200, {"season": season, "players": service.players(season)}
        if "until" not in query:
            return 200, {"season": season, "rows": service.table(season)}
        until = until_from(query)
        rows, left = service.until(season, until)
        return 200, {"season": season, "until": until.isoformat(), "open": left, "rows": rows}
    if method == "GET" and path == ["table.csv"]:
        season, until = season_from(query), until_from(query)
        sheet = Sheet(as_csv(service.until(season, until)[0]))
        sheet.name = f"table-{until}.csv"
        return 200, sheet
    if method == "GET" and len(path) == 2 and path[0] == "days":
        day = clock.read_day(path[1])
        return 200, {"day": day.isoformat(), "matches": service.day(day)}
    if method == "POST" and path == ["matches"]:
        return 201, service.report(body)
    if len(path) == 2 and path[0] == "matches":
        if method == "GET":
            return 200, service.match(path[1])
        if method == "PUT":
            return 200, service.correct(path[1], body)
        if method == "DELETE":
            service.delete(path[1])
            return 204, None
    if method == "PUT" and len(path) == 2 and path[0] == "teams":
        return 200, service.rename(path[1], body)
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
            status, data = answer(self.service, self.command, self.path, body)
        except LeagueError as error:
            status, data = error.status, {"error": str(error)}
            if isinstance(error, Conflict):
                data["id"] = error.match
        counted = status == 200 and urlsplit(self.path).path.strip("/") in ("table", "players")
        version = hashlib.sha256(json.dumps(data).encode()).hexdigest()[:20] if counted else None
        if version and self.headers.get("If-None-Match") == f'"{version}"':
            status, data = 304, None
        self.reply(status, data, version)

    do_GET = do_POST = do_PUT = do_DELETE = handle_any

    def reply(self, status, data, version):
        sheet = isinstance(data, Sheet)
        text = b"" if data is None else (data if sheet else json.dumps(data, ensure_ascii=False)).encode("utf-8")
        self.send_response(status)
        if version:
            self.send_header("ETag", f'"{version}"')
        if data is not None:
            self.send_header("Content-Type", "text/csv; charset=utf-8" if sheet else "application/json; charset=utf-8")
        if sheet:
            self.send_header("Content-Disposition", f'attachment; filename="{data.name}"')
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
