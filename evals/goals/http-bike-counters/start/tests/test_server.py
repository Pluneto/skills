import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from counters import times
from counters.server import Server


class ServerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.set_time("2026-03-10T12:00:00Z")
        os.environ["COUNTERS_CLOCK"] = str(self.folder / "clock")
        self.addCleanup(os.environ.pop, "COUNTERS_CLOCK", None)
        self.server = Server(self.folder / "counters.db", 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.counter = self.call("POST", "/counters", {"name": "Bridge", "zone": "Europe/Amsterdam"})[1]["id"]

    def set_time(self, text):
        fresh = self.folder / "clock.new"
        fresh.write_text(str(times.from_text(text)))
        fresh.replace(self.folder / "clock")

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, method=method)
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, json.loads(answer.read())
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def upload(self, *readings, boot="b1"):
        body = {"boot": boot, "readings": [{"seq": seq, "at": at, "count": count} for seq, at, count in readings]}
        self.assertEqual(self.call("POST", f"/counters/{self.counter}/readings", body),
                         (202, {"accepted": len(readings)}))

    def day(self, day):
        return self.call("GET", f"/counters/{self.counter}/days/{day}")[1]

    def assert_hours(self, day, hours):
        end = time.monotonic() + 5
        while self.day(day)["hours"] != hours and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(self.day(day), {"day": day, "hours": hours, "total": sum(hours.values())})

    def test_hours_of_the_clock_at_the_counter(self):
        self.upload((1, "2026-03-09T22:30:00Z", 3), (2, "2026-03-09T23:10:00Z", 4), (3, "2026-03-09T23:20:00Z", 5))
        self.assert_hours("2026-03-10", {"0": 9})
        self.assert_hours("2026-03-09", {"23": 3})
        self.assertEqual(self.call("GET", f"/counters/{self.counter}/total?from=2026-03-09&to=2026-03-10")[1]["total"],
                         12)

    def test_next_upload_is_added(self):
        self.upload((1, "2026-03-10T08:00:00Z", 3))
        self.assert_hours("2026-03-10", {"9": 3})
        self.upload((2, "2026-03-10T08:10:00Z", 4))
        self.assert_hours("2026-03-10", {"9": 7})

    def test_hours_stay_when_readings_go(self):
        self.upload((1, "2026-03-10T08:00:00Z", 3))
        self.assert_hours("2026-03-10", {"9": 3})
        self.set_time("2026-05-01T00:00:00Z")
        time.sleep(0.5)
        self.assert_hours("2026-03-10", {"9": 3})

    def test_input_checks(self):
        for reading in ({"seq": 0, "at": "2026-03-10T08:00:00Z", "count": 1}, {"seq": 1, "at": "today", "count": 1},
                        {"seq": 1, "at": "2026-03-10T08:00:00Z", "count": -1}):
            self.assertEqual(self.call("POST", f"/counters/{self.counter}/readings", {"readings": [reading]}),
                             (400, {"error": "bad_request"}))
        self.assertEqual(self.call("GET", "/counters/99/days/2026-03-10"), (404, {"error": "not_found"}))
        self.assertEqual(self.call("POST", "/counters", {"name": "x", "zone": "Nowhere"})[0], 400)
