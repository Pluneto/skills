import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from .cache import Cache
from .notes import Notes, Refused


def filled_text(body, field):
    value = body.get(field)
    if not isinstance(value, str) or not value.strip():
        raise Refused(422, f"invalid_{field}")
    return value.strip()


def page_changes(body):
    changes = {}
    if "title" in body:
        changes["title"] = filled_text(body, "title")
    if "text" in body:
        if not isinstance(body["text"], str):
            raise Refused(422, "invalid_text")
        changes["text"] = body["text"]
    if "draft" in body:
        if not isinstance(body["draft"], bool):
            raise Refused(422, "invalid_draft")
        changes["draft"] = body["draft"]
    if "notebook_id" in body:
        if type(body["notebook_id"]) is not int:
            raise Refused(422, "invalid_notebook_id")
        changes["notebook_id"] = body["notebook_id"]
    return changes


def list_notebooks(notes, user, query):
    return 200, {"notebooks": notes.notebooks(user)}


def add_notebook(notes, user, body):
    return 201, notes.add_notebook(user, filled_text(body, "name"))


def get_notebook(notes, user, query, notebook_id):
    return 200, notes.notebook(user, int(notebook_id))


def rename_notebook(notes, user, body, notebook_id):
    return 200, notes.rename_notebook(user, int(notebook_id), filled_text(body, "name"))


def delete_notebook(notes, user, body, notebook_id):
    notes.delete_notebook(user, int(notebook_id))
    return 204, None


def list_pages(notes, user, query, notebook_id):
    return 200, {"pages": notes.pages(user, int(notebook_id))}


def add_page(notes, user, body, notebook_id):
    page = page_changes({"text": "", "draft": False, **body, "title": body.get("title")})
    return 201, notes.add_page(user, int(notebook_id), page["title"], page["text"], page["draft"])


def get_page(notes, user, query, page_id):
    return 200, notes.page(user, int(page_id))


def change_page(notes, user, body, page_id):
    return 200, notes.change_page(user, int(page_id), page_changes(body))


def delete_page(notes, user, body, page_id):
    notes.delete_page(user, int(page_id))
    return 204, None


def search(notes, user, query):
    return 200, {"pages": notes.search(user, query.get("q", [""])[0].strip())}


def recent(notes, user, query):
    return 200, {"pages": notes.recent(user)}


def export(notes, user, query, notebook_id):
    parts = [f"# {notes.notebook(user, int(notebook_id))['name']}\n"]
    for page in notes.pages(user, int(notebook_id)):
        parts.append(f"## {page['title']}\n\n{page['text']}\n")
    return 200, "\n".join(parts)


def list_members(notes, user, query, notebook_id):
    return 200, {"members": notes.members(user, int(notebook_id))}


def set_member(notes, user, body, notebook_id, member):
    if body.get("role") not in ("reader", "writer"):
        raise Refused(422, "invalid_role")
    return 200, notes.set_member(user, int(notebook_id), unquote(member), body["role"])


def remove_member(notes, user, body, notebook_id, member):
    notes.remove_member(user, int(notebook_id), unquote(member))
    return 204, None


ROUTES = [
    ("GET", r"/notebooks", list_notebooks),
    ("POST", r"/notebooks", add_notebook),
    ("GET", r"/notebooks/(\d+)", get_notebook),
    ("PATCH", r"/notebooks/(\d+)", rename_notebook),
    ("DELETE", r"/notebooks/(\d+)", delete_notebook),
    ("GET", r"/notebooks/(\d+)/pages", list_pages),
    ("POST", r"/notebooks/(\d+)/pages", add_page),
    ("GET", r"/notebooks/(\d+)/export", export),
    ("GET", r"/notebooks/(\d+)/members", list_members),
    ("PUT", r"/notebooks/(\d+)/members/([^/]+)", set_member),
    ("DELETE", r"/notebooks/(\d+)/members/([^/]+)", remove_member),
    ("GET", r"/pages/(\d+)", get_page),
    ("PATCH", r"/pages/(\d+)", change_page),
    ("DELETE", r"/pages/(\d+)", delete_page),
    ("GET", r"/search", search),
    ("GET", r"/recent", recent),
]


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            status, body = self.route(raw)
        except Refused as refused:
            status, body = refused.status, {"error": refused.code}
        kind = "text/markdown; charset=utf-8" if isinstance(body, str) else "application/json"
        data = b"" if body is None else body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def route(self, raw):
        kind, _, token = self.headers.get("Authorization", "").partition(" ")
        user = self.server.users.get(token) if kind == "Bearer" else None
        if user is None:
            raise Refused(401, "unauthorized")
        url = urlsplit(self.path)
        for method, pattern, action in ROUTES:
            match = re.fullmatch(pattern, url.path)
            if match and method == self.command:
                break
        else:
            raise Refused(404, "not_found")
        if self.command == "GET":
            answer, version = self.server.cache.get(user, self.path)
            if answer is None:
                answer = action(self.server.notes, user, parse_qs(url.query), *match.groups())
                self.server.cache.put(user, self.path, answer, version)
            return answer
        body = {}
        if self.command != "DELETE":
            try:
                body = json.loads(raw)
            except ValueError:
                body = None
            if not isinstance(body, dict):
                raise Refused(400, "bad_json")
        try:
            return action(self.server.notes, user, body, *match.groups())
        finally:
            self.server.cache.forget()

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = answer

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, db, users, port, max_pages=500):
        self.notes = Notes(db, max_pages, set(users.values()))
        self.users = users
        self.cache = Cache()
        super().__init__(("127.0.0.1", port), Handler)

    def server_close(self):
        super().server_close()
        self.notes.close()
