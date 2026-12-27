from http import HTTPStatus
from urllib.parse import parse_qs

from desk import pages


class Reply(Exception):
    def __init__(self, status, body="", kind="text/html; charset=utf-8", headers=()):
        super().__init__(status)
        self.status, self.body, self.headers = status, body, [("Content-Type", kind), *headers]

    def send(self, start_response):
        body = self.body.encode("utf-8")
        start_response(f"{self.status} {HTTPStatus(self.status).phrase}", [*self.headers, ("Content-Length", str(len(body)))])
        return [body]


class Request:
    def __init__(self, environ, sessions):
        self.method, self.path = environ["REQUEST_METHOD"], environ.get("PATH_INFO") or "/"
        self.query = parse_qs(environ.get("QUERY_STRING", ""))
        size = int(environ.get("CONTENT_LENGTH") or 0) if self.method == "POST" else 0
        self.form = parse_qs(environ["wsgi.input"].read(size).decode("utf-8", "replace"), keep_blank_values=True) if size else {}
        self.person = sessions.find(environ)

    def value(self, name):
        return self.form.get(name, [""])[0].strip()


def redirect(path, headers=()):
    return Reply(303, headers=[("Location", path), *headers])


def not_found(person=None):
    return Reply(404, pages.problem("Not found", "There is nothing at this address.", person))


def refuse(why, person=None):
    return Reply(409, pages.problem("This can't be done now", why, person))


def forbidden(person):
    return Reply(403, pages.problem("Not allowed", "You may not do this.", person))
