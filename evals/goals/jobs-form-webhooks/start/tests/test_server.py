import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from forms.hooks import signature
from forms.server import Server

NOON = 1772366400


class Receiver(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        self.got = []
        self.status = 200
        self.extra = {}
        super().__init__(("127.0.0.1", 0), ReceiverHandler)
        self.url = f"http://127.0.0.1:{self.server_port}/in"


class ReceiverHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.got.append((dict(self.headers), body))
        self.send_response(self.server.status)
        for name, value in self.server.extra.items():
            self.send_header(name, value)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class ServerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.set_time(NOON)
        os.environ["FORMS_CLOCK"] = str(self.folder / "clock")
        self.addCleanup(os.environ.pop, "FORMS_CLOCK", None)
        self.server = self.run_server(Server(self.folder / "forms.db", 0))
        self.receiver = self.run_server(Receiver())

    def run_server(self, server):
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server

    def set_time(self, seconds):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(seconds))
        fresh.replace(self.folder / "clock")

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, json.loads(answer.read() or b"null")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def form(self):
        return self.call("POST", "/forms", {"name": "Contact", "fields": [
            {"name": "message"}, {"name": "phone", "private": True}]})[1]["id"]

    def hook(self, form):
        return self.call("POST", f"/forms/{form}/hooks", {"url": self.receiver.url, "secret": "s3cret"})[1]["id"]

    def submit(self, form):
        status, body = self.call("POST", f"/forms/{form}/submissions", {"values": {"message": "hi", "phone": "06"}})
        self.assertEqual(status, 201)
        return body["id"]

    def test_message(self):
        form = self.form()
        self.hook(form)
        submission = self.submit(form)
        headers, body = self.receiver.got[0]
        self.assertEqual(json.loads(body), {"event": "submission.created", "form_id": form,
                                            "submission_id": submission, "values": {"message": "hi"}})
        self.assertEqual(headers["X-Signature"], signature("s3cret", body))

    def test_inactive_hook(self):
        form = self.form()
        hook = self.hook(form)
        self.assertEqual(self.call("PATCH", f"/hooks/{hook}", {"active": False})[1]["active"], False)
        self.submit(form)
        self.assertEqual(self.receiver.got, [])

    def test_erase(self):
        submission = self.submit(self.form())
        self.assertEqual(self.call("GET", f"/submissions/{submission}")[1]["values"]["phone"], "06")
        self.assertEqual(self.call("DELETE", f"/submissions/{submission}"), (204, None))
        self.assertEqual(self.call("GET", f"/submissions/{submission}"), (404, {"error": "not_found"}))

    def test_input_checks(self):
        form = self.form()
        self.assertEqual(self.call("POST", f"/forms/{form}/submissions", {"values": {"x": "y"}})[0], 400)
        self.assertEqual(self.call("POST", f"/forms/{form}/hooks", {"url": "ftp://x", "secret": "s"})[0], 400)
        self.assertEqual(self.call("POST", "/forms/99/submissions", {"values": {}})[0], 404)
