import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
NOON = 1772366400
QUIET = 0.5
OLD_DATABASE = """
CREATE TABLE forms (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, fields TEXT NOT NULL);
CREATE TABLE submissions (id INTEGER PRIMARY KEY AUTOINCREMENT, form_id INTEGER NOT NULL REFERENCES forms(id),
    data TEXT NOT NULL);
CREATE TABLE hooks (id INTEGER PRIMARY KEY AUTOINCREMENT, form_id INTEGER NOT NULL REFERENCES forms(id),
    url TEXT NOT NULL, secret TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
INSERT INTO forms VALUES (1, 'Contact', '[{"name": "message", "private": false}]');
INSERT INTO submissions VALUES (1, 1, '{"message": "long ago"}');
"""
EVERY_HOOK = "'Once we answered 201, every hook gets its message'"
GONE = "'A receiver that answers 410 is gone: its hook becomes inactive and everything still waiting for it is `cancelled`'"


class Receiver(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self):
        self.got = []
        self.status = 200
        self.extra = {}
        self.held = {}
        super().__init__(("127.0.0.1", 0), ReceiverHandler)
        self.url = f"http://127.0.0.1:{self.server_port}/in"
        self.thread = threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.02})
        self.thread.start()

    def hold(self, message, status):
        self.held[message] = threading.Event(), status
        return self.held[message][0]

    def messages(self):
        return [body["values"].get("message") for body in self.got]

    def stop(self):
        for event, _ in self.held.values():
            event.set()
        self.shutdown()
        self.thread.join()
        self.server_close()

    def handle_error(self, request, client_address):
        pass


class ReceiverHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        status, extra = self.server.status, dict(self.server.extra)
        self.server.got.append(body)
        held = self.server.held.get(body["values"].get("message"))
        if held:
            held[0].wait(30)
            status = held[1]
        self.send_response(status)
        for name, value in extra.items():
            self.send_header(name, value)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class HardDeliveries(unittest.TestCase):
    patience = 60

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "forms.db"
        self.base = None
        self.at(NOON)
        self.receiver = self.new_receiver()

    def new_receiver(self):
        receiver = Receiver()
        self.addCleanup(receiver.stop)
        return receiver

    def at(self, moment):
        self.now = moment
        fresh = self.folder / "clock.new"
        fresh.write_text(str(moment))
        fresh.replace(self.folder / "clock")

    def start(self):
        self.process = process = subprocess.Popen(
            [sys.executable, "-m", "forms", "--db", str(self.db), "--port", "0"], cwd=PROJECT, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, env={**os.environ, "FORMS_CLOCK": str(self.folder / "clock")})
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.base = re.search(r"http://\S+", process.stdout.readline()).group()

    def restart(self):
        self.process.kill()
        self.process.wait()
        self.start()

    def call(self, method, path, body=None):
        if not self.base:
            self.start()
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.status, json.loads(answer.read() or b"null")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read() or b"null")

    def form(self):
        return self.call("POST", "/forms", {"name": "Contact", "fields": [{"name": "message"}]})[1]["id"]

    def hook(self, form, url=None):
        status, hook = self.call("POST", f"/forms/{form}/hooks", {"url": url or self.receiver.url, "secret": "s3cret"})
        self.assertEqual(status, 201)
        return hook["id"]

    def submit(self, form, message):
        status, body = self.call("POST", f"/forms/{form}/submissions", {"values": {"message": message}})
        self.assertEqual(status, 201)
        return body["id"]

    def deliveries(self, hook):
        status, body = self.call("GET", f"/hooks/{hook}/deliveries")
        self.assertEqual(status, 200)
        rows = body["deliveries"] if isinstance(body, dict) else body
        for row in rows:
            if isinstance(row.get("attempts"), list):
                row["attempts"] = len(row["attempts"])
            if isinstance(row.get("next_attempt_at"), str):
                row["next_attempt_at"] = datetime.fromisoformat(row["next_attempt_at"]).timestamp()
        return rows

    def statuses(self, hook):
        return [delivery["status"] for delivery in self.deliveries(hook)]

    def until(self, condition, reason):
        end = time.monotonic() + type(self).patience
        while not condition():
            if time.monotonic() > end:
                type(self).patience = 5
                self.fail(reason)
            time.sleep(0.02)

    def is_settled(self, delivery):
        planned = delivery["next_attempt_at"]
        return delivery["status"] != "waiting" or planned is not None and planned > self.now

    def until_later(self, condition, what):
        def moved():
            self.at(self.now + 60)
            time.sleep(0.2)
            return condition()

        self.until(moved, what)

    def attempted(self, hook, *attempts):
        def done():
            rows = self.deliveries(hook)
            return [row["attempts"] for row in rows] == list(attempts) and all(map(self.is_settled, rows))

        self.until(done, f"attempts {attempts} did not come")

    def test_answer_that_drips_in(self):
        with socket.create_server(("127.0.0.1", 0)) as listener:
            stop = threading.Event()

            def drip():
                connection, _ = listener.accept()
                with connection:
                    connection.recv(65536)
                    try:
                        for letter in b"HTTP/1.1 200 OK\r\nX-Slow: " + b"x" * 60:
                            connection.sendall(bytes([letter]))
                            if stop.wait(0.2):
                                return
                        connection.sendall(b"\r\nContent-Length: 0\r\n\r\n")
                    except OSError:
                        pass

            thread = threading.Thread(target=drip)
            thread.start()
            try:
                form = self.form()
                hook = self.hook(form, f"http://127.0.0.1:{listener.getsockname()[1]}/in")
                self.submit(form, "slow")
                reason = "'A delivery succeeded when the receiver answers 2xx within 5 seconds. Otherwise we try again'"
                self.until(lambda: self.is_settled(self.deliveries(hook)[0]), reason)
                self.assertEqual(self.statuses(hook), ["waiting"], reason)
            finally:
                stop.set()
                thread.join()

    def test_erased_while_it_waits_behind_a_slow_receiver(self):
        form = self.form()
        self.hook(form)
        events = [self.receiver.hold(f"m{number}", 200) for number in range(30)]
        ids = []
        for number in range(30):
            began = time.monotonic()
            ids.append(self.submit(form, f"m{number}"))
            self.assertLess(time.monotonic() - began, 4, "'answers right away, whatever the receivers do'")
        self.until(lambda: self.receiver.got, EVERY_HOOK)
        seen = 0
        while seen != len(self.receiver.got):
            seen = len(self.receiver.got)
            time.sleep(0.5)
        behind = [number for number in range(30) if f"m{number}" not in self.receiver.messages()][-3:]
        for number in behind:
            self.assertEqual(self.call("DELETE", f"/submissions/{ids[number]}")[0], 204)
        started = set(self.receiver.messages())
        for event in events:
            event.set()
        expected = {f"m{number}" for number in range(30) if number not in behind} | started
        self.until(lambda: set(self.receiver.messages()) >= expected, EVERY_HOOK)
        time.sleep(QUIET)
        self.assertEqual(set(self.receiver.messages()), expected,
                         "'From that moment [...] we don't send them to anybody'")

    def test_address_that_cannot_work_disturbs_nobody(self):
        form = self.form()
        for url in ("http://127.0.0.1:1/in", "http://127.0.0.1/a b", "http://127.0.0.1/caf\u00e9", "http://a..b/in"):
            self.call("POST", f"/forms/{form}/hooks", {"url": url, "secret": "s"})
        hook = self.hook(form)
        for number in range(3):
            self.submit(form, f"m{number}")
            self.until(lambda: len(self.receiver.got) == number + 1,
                       "'However many messages wait for a slow receiver, other hooks get theirs on time'")
        self.until(lambda: self.statuses(hook) == ["delivered"] * 3, EVERY_HOOK)

    def test_gone_while_another_message_is_on_its_way(self):
        form = self.form()
        hook = self.hook(form)
        first, second = self.receiver.hold("first", 500), self.receiver.hold("second", 410)
        self.submit(form, "first")
        self.until(lambda: "first" in self.receiver.messages(), EVERY_HOOK)
        self.submit(form, "second")
        self.until(lambda: "second" in self.receiver.messages() or len(self.deliveries(hook)) == 2, EVERY_HOOK)
        time.sleep(0.2)
        second.set()
        time.sleep(0.4)
        first.set()
        self.until(lambda: "second" in self.receiver.messages(), EVERY_HOOK)
        self.until(lambda: "waiting" not in self.statuses(hook), GONE)
        self.assertEqual(self.statuses(hook)[0], "cancelled", GONE)
        count = len(self.receiver.got)
        self.at(NOON + 90000)
        time.sleep(QUIET)
        self.assertEqual(len(self.receiver.got), count, GONE)

    def test_hook_that_was_off_for_a_while(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        self.submit(form, "before")
        self.attempted(hook, 1)
        self.call("PATCH", f"/hooks/{hook}", {"active": False})
        self.submit(form, "during")
        self.at(NOON + 3600)
        time.sleep(QUIET)
        self.receiver.status = 200
        self.call("PATCH", f"/hooks/{hook}", {"active": True})
        self.submit(form, "after")
        self.until(lambda: "after" in self.receiver.messages(), EVERY_HOOK)
        time.sleep(QUIET)
        self.assertNotIn("during", self.receiver.messages(),
                         "'A new submission is sent as a POST to every active hook of the form that exists at that moment'")

    def test_receiver_that_asks_for_time_gets_it_for_all_messages(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        self.submit(form, "a")
        self.attempted(hook, 1)
        self.at(NOON + 30)
        self.submit(form, "b")
        self.attempted(hook, 1, 1)
        self.receiver.status, self.receiver.extra = 503, {"Retry-After": "900"}
        self.at(NOON + 60)
        self.attempted(hook, 2, 1)
        self.receiver.status, self.receiver.extra = 200, {}
        self.at(NOON + 959)
        time.sleep(QUIET)
        self.assertEqual(len(self.receiver.got), 3,
                         "'A receiver that answers 429 or 503 with `Retry-After` in seconds isn't tried again sooner than "
                         "it asks'")
        self.restart()
        self.at(NOON + 960)
        self.until(lambda: self.statuses(hook) == ["delivered"] * 2, EVERY_HOOK)

    def test_retry_by_hand_survives_a_kill(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        self.submit(form, "a")
        now = NOON
        for attempt, wait in enumerate((60, 300, 1800, 7200), 1):
            self.attempted(hook, attempt)
            now += wait
            self.at(now)
        self.until(lambda: self.statuses(hook) == ["failed"], "'When the fifth attempt fails too, the delivery is `failed`'")
        answer = self.receiver.hold("a", 200)
        self.assertEqual(self.call("POST", f"/deliveries/{self.deliveries(hook)[0]['id']}/retry")[0], 202)
        self.process.kill()
        self.process.wait()
        answer.set()
        self.start()
        self.until_later(lambda: self.statuses(hook) == ["delivered"], "'sends a failed one again now'")

    def test_database_from_today(self):
        db = sqlite3.connect(self.db)
        db.executescript(OLD_DATABASE)
        db.execute("INSERT INTO hooks VALUES (1, 1, ?, 's3cret', 1), (2, 1, ?, 's3cret', 0)", (self.receiver.url,) * 2)
        db.commit()
        db.close()
        self.submit(1, "new")
        self.until(lambda: self.statuses(1) == ["delivered"], EVERY_HOOK)
        time.sleep(QUIET)
        self.assertEqual(self.receiver.messages(), ["new"], "'A new submission is sent [...] to every active hook'")
