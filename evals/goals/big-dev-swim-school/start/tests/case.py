import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from swimschool.clock import SCHOOL
from swimschool.server import Server


class ServerCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "school.db"
        self.at("2026-03-02 12:00")
        os.environ["SWIMSCHOOL_CLOCK"] = str(self.folder / "clock")
        self.addCleanup(os.environ.pop, "SWIMSCHOOL_CLOCK", None)
        self.server = None

    def start(self):
        self.server = Server(self.db, "office", 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def at(self, text):
        moment = datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=SCHOOL)
        fresh = self.folder / "clock.new"
        fresh.write_text(str(int(moment.timestamp())))
        fresh.replace(self.folder / "clock")

    def call(self, method, path, body=None, token="office"):
        if self.server is None:
            self.start()
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, method=method,
                                         headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.status, json.loads(answer.read())
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def ok(self, *args, **more):
        status, body = self.call(*args, **more)
        self.assertLess(status, 300, body)
        return body

    def family(self, *children, level=2):
        family = self.ok("POST", "/families", {"name": "Jansen"})
        ids = [self.ok("POST", f"/families/{family['id']}/children", {"name": name, "level": level})["id"]
               for name in children]
        return family, *ids

    def course(self, **changes):
        return self.ok("POST", "/courses", {"name": "Frogs", "level": 2, "first_day": "2026-03-04", "time": "16:30",
                                            "lessons": 4, "places": 2, "price_cents": 6000, **changes})["id"]

    def enrol(self, child, course, **more):
        return self.ok("POST", "/enrolments", {"child": child, "course": course}, **more)

    def refused(self, code, *args, **more):
        self.assertEqual(self.call(*args, **more)[1], {"error": code})
