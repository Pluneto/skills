import http.client
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
LOCKERS = [{"number": n, "size": size, "broken": False} for n, size in enumerate("SSSSSSMMLL", 1)]


def parcel(ident, code, arrived="2026-11-03T18:00:00Z", **more):
    return {"id": ident, "name": f"Name {ident}", "phone": f"+1555{ident:04}", "size": "S", "locker": ident, "code": code,
            "state": "waiting", "arrived": arrived, "closed": None, "paid": None, "reminders": [], **more}


def old_parcel(ident, code, arrived="2026-11-03T18:00:00Z", **more):
    return {"id": ident, "name": f"Name {ident}", "phone": f"+1555{ident:04}", "size": "S", "locker": ident, "code": code,
            "arrived": arrived, "closed": None, **more}


class Wall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "data.json"
        self.port = None
        self.env = {**os.environ, "LOCKERS_CLOCK": str(self.folder / "clock"), "PYTHONIOENCODING": "utf-8"}
        self.at("2026-11-03T18:00:00Z")

    def at(self, moment):
        draft = self.folder / "clock.new"
        draft.write_text(moment)
        os.replace(draft, self.folder / "clock")

    def numbers(self, *numbers):
        (self.folder / "numbers").write_text("".join(f"{n}\n" for n in numbers))
        self.env["LOCKERS_NUMBERS"] = str(self.folder / "numbers")

    def fill(self, *parcels, zone="America/Halifax", lockers=LOCKERS):
        self.file.write_text(json.dumps({"zone": zone, "lockers": lockers, "parcels": list(parcels)}))

    def start(self, *parcels, **more):
        if not self.file.exists() or parcels or more:
            self.fill(*parcels, **more)
        process = subprocess.Popen([sys.executable, "-m", "lockers", "serve", str(self.file), "--port", "0"], cwd=PROJECT, env=self.env,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.port = int(process.stdout.readline().split()[-1])

    def ask(self, method, path, body=None):
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            link.request(method, path, None if body is None else json.dumps(body))
            answer = link.getresponse()
            return answer.status, json.loads(answer.read() or b"null")
        finally:
            link.close()

    def post(self, path, body=None):
        return self.ask("POST", path, body or {})

    def get(self, path):
        status, answer = self.ask("GET", path)
        self.assertEqual(status, 200, answer)
        return answer

    def one(self, ident):
        return self.get(f"/parcels/{ident}")

    def drop(self, size="S", name="Ann", phone="+15550100"):
        status, answer = self.post("/parcels", {"size": size, "name": name, "phone": phone})
        self.assertEqual(status, 201, answer)
        return answer

    def open(self, code, **more):
        return self.post("/open", {"code": code, **more})

    def error(self, answer):
        return answer[0], (answer[1] or {}).get("error")

    def job(self, delay=0):
        return subprocess.Popen([sys.executable, "-m", "lockers", "nightly", str(self.file)], cwd=PROJECT, text=True,
                                env={**self.env, "LOCKERS_GATEWAY_DELAY": str(delay)}, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def nightly(self):
        process = self.job()
        out, err = process.communicate(timeout=60)
        self.assertEqual(process.returncode, 0, err[-500:])
        return out.strip()

    def report(self, month):
        run = subprocess.run([sys.executable, "-m", "lockers", "report", str(self.file), month], cwd=PROJECT, env=self.env,
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr[-500:])
        return run.stdout.splitlines()

    def outbox(self, *kinds):
        path = self.folder / "outbox.jsonl"
        text = path.read_text() if path.exists() else ""
        lines = [json.loads(line) for line in text.splitlines(keepends=True) if line.endswith("\n")]
        return [line for line in lines if not kinds or line["kind"] in kinds]

    def reminders(self):
        return [(m["parcel"], m["kind"]) for m in self.outbox("first", "final")]

    def days(self, *moments):
        found = []
        for moment in moments:
            self.at(moment)
            before = len(self.reminders())
            self.nightly()
            found.append([kind for _, kind in self.reminders()[before:]])
        return found

    def wait_for(self, what):
        end = time.monotonic() + 60
        while not what():
            self.assertLess(time.monotonic(), end, "nothing happened for 60 seconds")
            time.sleep(0.02)
