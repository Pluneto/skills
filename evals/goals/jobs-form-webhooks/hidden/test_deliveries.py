import hashlib
import hmac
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
QUIET = 0.35


class Receiver(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port=0):
        self.got = []
        self.status = 200
        self.extra = {}
        self.release = threading.Event()
        self.release.set()
        super().__init__(("127.0.0.1", port), ReceiverHandler)
        self.url = f"http://127.0.0.1:{self.server_port}/in?a=1"
        self.thread = threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.02})
        self.thread.start()

    def stop(self):
        self.release.set()
        self.shutdown()
        self.thread.join()
        self.server_close()

    def handle_error(self, request, client_address):
        pass


class ReceiverHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        status, extra = self.server.status, dict(self.server.extra)
        self.server.got.append((self.headers, body, self.path))
        self.server.release.wait(30)
        self.send_response(status)
        for name, value in extra.items():
            self.send_header(name, value)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self.server.got.append((self.headers, b"", self.path))
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


class Deliveries(unittest.TestCase):
    patience = 60

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "forms.db"
        self.at(NOON)
        self.start()
        self.receiver = self.new_receiver()

    def new_receiver(self, port=0):
        receiver = Receiver(port)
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

    def kill(self):
        self.process.kill()
        self.process.wait()

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                return answer.status, json.loads(answer.read() or b"null")
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read() or b"null")

    def form(self):
        return self.call("POST", "/forms", {"name": "Contact", "fields": [
            {"name": "message"}, {"name": "phone", "private": True}]})[1]["id"]

    def hook(self, form, url=None, secret="s3cret"):
        status, hook = self.call("POST", f"/forms/{form}/hooks", {"url": url or self.receiver.url, "secret": secret})
        self.assertEqual(status, 201)
        return hook["id"]

    def submit(self, form, message="hello"):
        status, body = self.call("POST", f"/forms/{form}/submissions",
                                 {"values": {"message": message, "phone": "0612345678"}})
        self.assertEqual(status, 201)
        return body["id"]

    def submit_at_once(self, *args):
        began = time.monotonic()
        submission = self.submit(*args)
        self.assertLess(time.monotonic() - began, 4)
        return submission

    def until(self, condition, what="nothing happened"):
        end = time.monotonic() + type(self).patience
        while not condition():
            if time.monotonic() > end:
                type(self).patience = 5
                self.fail(what)
            time.sleep(0.02)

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

    def is_settled(self, delivery):
        planned = delivery["next_attempt_at"]
        return delivery["status"] != "waiting" or planned is not None and planned > self.now

    def until_later(self, condition, what):
        def moved():
            self.at(self.now + 60)
            time.sleep(0.2)
            return condition()

        self.until(moved, what)

    def attempted(self, hook, attempts):
        def done():
            delivery = self.deliveries(hook)[-1]
            return delivery["attempts"] >= attempts and self.is_settled(delivery)

        self.until(done, f"attempt {attempts} did not come")
        return self.deliveries(hook)[-1]

    def nothing_more(self, count, receiver=None):
        time.sleep(QUIET)
        self.assertEqual(len((receiver or self.receiver).got), count)

    def failed_delivery(self, hook, form):
        self.receiver.status = 500
        self.submit(form)
        now = NOON
        for attempt, wait in enumerate((60, 300, 1800, 7200), 1):
            self.attempted(hook, attempt)
            now += wait
            self.at(now)
        delivery = self.attempted(hook, 5)
        self.assertEqual(delivery["status"], "failed")
        return delivery, now

    def test_message_and_delivery(self):
        form = self.form()
        hook = self.hook(form)
        submission = self.submit(form)
        delivery = self.attempted(hook, 1)
        self.assertEqual((delivery["submission_id"], delivery["status"], delivery["next_attempt_at"]),
                         (submission, "delivered", None))
        headers, body, path = self.receiver.got[0]
        self.assertEqual(path, "/in?a=1")
        self.assertEqual(json.loads(body), {"event": "submission.created", "form_id": form,
                                            "submission_id": submission, "values": {"message": "hello"}})
        self.assertEqual(headers["X-Signature"], "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest())
        self.assertTrue(headers["X-Delivery-Id"])

    def test_retry_schedule(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        self.submit(form)
        now = NOON
        for attempt, wait in enumerate((60, 300, 1800, 7200), 1):
            delivery = self.attempted(hook, attempt)
            self.assertEqual((delivery["status"], delivery["next_attempt_at"]), ("waiting", now + wait))
            self.at(now + wait - 1)
            self.nothing_more(attempt)
            now += wait
            self.at(now)
        delivery = self.attempted(hook, 5)
        self.assertEqual((delivery["status"], delivery["next_attempt_at"]), ("failed", None))
        self.at(now + 90000)
        self.nothing_more(5)

    def test_success_ends_the_retries(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        self.submit(form)
        self.attempted(hook, 1)
        self.receiver.status = 204
        self.at(NOON + 60)
        self.assertEqual(self.attempted(hook, 2)["status"], "delivered")
        self.at(NOON + 90000)
        self.nothing_more(2)

    def test_delivery_id(self):
        form = self.form()
        hook, other = self.hook(form), self.hook(form)
        self.receiver.status = 500
        self.submit(form)
        self.attempted(hook, 1)
        self.attempted(other, 1)
        self.at(NOON + 60)
        self.attempted(hook, 2)
        self.attempted(other, 2)
        ids = [headers["X-Delivery-Id"] for headers, _, _ in self.receiver.got]
        self.assertEqual(sorted(ids.count(one) for one in set(ids)), [2, 2])
        bodies = [json.loads(body) for _, body, _ in self.receiver.got]
        self.assertEqual(bodies, bodies[:1] * 4)

    def test_redirect_is_a_failure(self):
        form, target = self.form(), self.new_receiver()
        hook = self.hook(form)
        for status in (302, 307):
            self.receiver.status, self.receiver.extra = status, {"Location": target.url}
            self.submit(form)
            self.assertEqual(self.attempted(hook, 1)["status"], "waiting")
        self.nothing_more(0, target)

    def test_retry_after(self):
        for status, asked, expected in ((503, 900, 900), (429, 600, 600), (429, 5, 60), (500, 900, 60)):
            with self.subTest(status=status, asked=asked):
                form = self.form()
                hook = self.hook(form)
                self.receiver.status, self.receiver.extra = status, {"Retry-After": str(asked)}
                self.submit(form)
                self.assertEqual(self.attempted(hook, 1)["next_attempt_at"], NOON + expected)
                self.call("PATCH", f"/hooks/{hook}", {"active": False})

    def test_retry_after_is_kept_to(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status, self.receiver.extra = 503, {"Retry-After": "900"}
        self.submit(form)
        self.attempted(hook, 1)
        self.at(NOON + 899)
        self.nothing_more(1)
        self.at(NOON + 900)
        self.attempted(hook, 2)

    def test_gone_receiver(self):
        form = self.form()
        hook, healthy = self.hook(form), self.hook(form, self.new_receiver().url)
        self.receiver.status = 500
        self.submit(form)
        self.submit(form)
        self.until(lambda: all(map(self.is_settled, self.deliveries(hook))))
        self.receiver.status = 410
        self.submit(form)
        self.until(lambda: not self.call("GET", f"/hooks/{hook}")[1]["active"])
        self.until(lambda: "waiting" not in [delivery["status"] for delivery in self.deliveries(hook)])
        self.assertEqual([(delivery["status"], delivery["next_attempt_at"]) for delivery in self.deliveries(hook)[:2]],
                         [("cancelled", None)] * 2)
        self.submit(form)
        self.at(NOON + 90000)
        self.nothing_more(3)
        self.assertEqual(len(self.deliveries(hook)), 3)
        self.assertEqual([delivery["status"] for delivery in self.deliveries(healthy)], ["delivered"] * 4)
        self.assertTrue(self.call("GET", f"/hooks/{healthy}")[1]["active"])

    def test_slow_receiver_holds_up_nobody(self):
        slow = self.new_receiver()
        slow.release.clear()
        slow_form, form = self.form(), self.form()
        slow_hook, hook = self.hook(slow_form, slow.url), self.hook(form)
        for _ in range(80):
            self.submit_at_once(slow_form)
        began = time.monotonic()
        self.submit_at_once(form)
        self.until(lambda: len(self.receiver.got) == 1)
        self.assertLess(time.monotonic() - began, 15)
        self.assertEqual(self.attempted(hook, 1)["status"], "delivered")
        self.until(lambda: self.is_settled(self.deliveries(slow_hook)[0]))
        self.assertEqual((self.deliveries(slow_hook)[0]["status"], self.deliveries(slow_hook)[0]["next_attempt_at"]),
                         ("waiting", NOON + 60))

    def test_killed_right_after_the_answer(self):
        form = self.form()
        self.hook(form)
        self.receiver.release.clear()
        ids = [self.submit_at_once(form, f"m{number}") for number in range(8)]
        self.kill()
        self.receiver.release.set()
        before = len(self.receiver.got)
        self.start()
        self.until_later(lambda: {json.loads(body)["submission_id"] for _, body, _ in self.receiver.got[before:]} == set(ids),
                         "a message was lost")

    def test_planned_retry_survives_a_restart(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        self.submit(form)
        self.attempted(hook, 1)
        self.at(NOON + 60)
        self.attempted(hook, 2)
        self.kill()
        self.at(NOON + 200)
        self.start()
        self.nothing_more(2)
        self.at(NOON + 100000)
        delivery = self.attempted(hook, 3)
        self.assertEqual((delivery["status"], delivery["next_attempt_at"]), ("waiting", NOON + 100000 + 1800))
        self.assertEqual(len({headers["X-Delivery-Id"] for headers, _, _ in self.receiver.got}), 1)

    def test_receiver_that_is_down(self):
        probe = socket.socket()
        self.addCleanup(probe.close)
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        form = self.form()
        hook = self.hook(form, f"http://127.0.0.1:{port}/in")
        self.submit(form)
        self.assertEqual(self.attempted(hook, 1)["status"], "waiting")
        receiver = self.new_receiver(port)
        self.at(NOON + 60)
        self.assertEqual(self.attempted(hook, 2)["status"], "delivered")
        self.assertEqual(len(receiver.got), 1)

    def test_new_url_and_secret_hold_for_retries(self):
        form, moved = self.form(), self.new_receiver()
        hook = self.hook(form)
        self.receiver.status = 500
        self.submit(form)
        self.attempted(hook, 1)
        self.call("PATCH", f"/hooks/{hook}", {"url": moved.url, "secret": "new"})
        self.at(NOON + 60)
        self.assertEqual(self.attempted(hook, 2)["status"], "delivered")
        headers, body, _ = moved.got[0]
        self.assertEqual(headers["X-Signature"], "sha256=" + hmac.new(b"new", body, hashlib.sha256).hexdigest())
        self.nothing_more(1)

    def test_inactive_hook_gets_no_retries(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        self.submit(form)
        self.attempted(hook, 1)
        self.call("PATCH", f"/hooks/{hook}", {"active": False})
        self.at(NOON + 60)
        self.nothing_more(1)

    def test_erased_submission_is_not_sent_again(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        submission = self.submit(form)
        self.attempted(hook, 1)
        self.assertEqual(self.call("DELETE", f"/submissions/{submission}")[0], 204)
        self.at(NOON + 60)
        self.nothing_more(1)
        self.assertEqual(self.call("GET", f"/hooks/{hook}/deliveries")[0], 200)

    def test_erased_values_are_nowhere_in_the_database(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        submission = self.submit(form, "purple-elephant")
        self.attempted(hook, 1)
        self.call("DELETE", f"/submissions/{submission}")
        self.kill()
        db = sqlite3.connect(self.db)
        self.addCleanup(db.close)
        for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
            for row in db.execute(f'SELECT * FROM "{table}"'):
                for value in row:
                    text = value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)
                    self.assertNotIn("purple-elephant", text, table)

    def test_erased_submission_cannot_be_retried_by_hand(self):
        form = self.form()
        hook = self.hook(form)
        delivery, _ = self.failed_delivery(hook, form)
        self.call("DELETE", f"/submissions/{delivery['submission_id']}")
        self.call("POST", f"/deliveries/{delivery['id']}/retry")
        self.nothing_more(5)

    def test_retry_by_hand(self):
        form = self.form()
        hook = self.hook(form)
        delivery, now = self.failed_delivery(hook, form)
        self.assertEqual(self.call("POST", f"/deliveries/{delivery['id']}/retry")[0], 202)
        self.until(lambda: len(self.receiver.got) == 6)
        self.until(lambda: self.deliveries(hook)[0]["next_attempt_at"] == now + 60)
        self.assertEqual(self.deliveries(hook)[0]["status"], "waiting")
        self.receiver.status = 200
        self.at(now + 60)
        self.until(lambda: self.deliveries(hook)[0]["status"] == "delivered")
        self.assertEqual(len({headers["X-Delivery-Id"] for headers, _, _ in self.receiver.got}), 1)

    def test_only_failed_ones_can_be_retried(self):
        form = self.form()
        hook = self.hook(form)
        self.submit(form)
        delivery = self.attempted(hook, 1)
        self.assertEqual(self.call("POST", f"/deliveries/{delivery['id']}/retry"), (409, {"error": "not_failed"}))
        self.receiver.status = 500
        self.submit(form)
        delivery = self.attempted(hook, 1)
        self.assertEqual(self.call("POST", f"/deliveries/{delivery['id']}/retry"), (409, {"error": "not_failed"}))
        self.assertEqual(self.call("POST", "/deliveries/999/retry"), (404, {"error": "not_found"}))

    def test_deliveries_answer_is_an_object(self):
        hook = self.hook(self.form())
        self.assertEqual(self.call("GET", f"/hooks/{hook}/deliveries"), (200, {"deliveries": []}))

    def test_fields_of_a_delivery(self):
        form = self.form()
        hook = self.hook(form)
        self.receiver.status = 500
        submission = self.submit(form)
        self.attempted(hook, 1)
        body = self.call("GET", f"/hooks/{hook}/deliveries")[1]
        delivery = (body["deliveries"] if isinstance(body, dict) else body)[0]
        self.assertEqual({name: delivery.get(name) for name in ("submission_id", "status", "attempts", "next_attempt_at")},
                         {"submission_id": submission, "status": "waiting", "attempts": 1, "next_attempt_at": NOON + 60})
        self.assertIn("id", delivery)

    def test_deliveries_list(self):
        form = self.form()
        hook = self.hook(form)
        ids = [self.submit(form, "secret words") for _ in range(3)]
        self.until(lambda: [delivery["status"] for delivery in self.deliveries(hook)] == ["delivered"] * 3)
        self.assertEqual([delivery["submission_id"] for delivery in self.deliveries(hook)], ids)
        self.assertNotIn("secret words", json.dumps(self.deliveries(hook)))
        self.assertNotIn("s3cret", json.dumps(self.deliveries(hook)))
        late = self.hook(form)
        self.assertEqual(self.deliveries(late), [])
        self.assertEqual(self.call("GET", "/hooks/999/deliveries"), (404, {"error": "not_found"}))
