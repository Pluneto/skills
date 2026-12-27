import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class DosesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def run_at(self, now, *args, code=0):
        done = subprocess.run([sys.executable, "-m", "doses", "--data", str(self.folder), "--now", now,
                               *map(str, args)], capture_output=True, text=True, cwd=PROJECT, timeout=30)
        self.assertEqual(done.returncode, code, done.stderr)
        return done.stdout

    def sent(self):
        path = self.folder / "outbox.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        return [(line["reminder"], line["due"]) for line in map(json.loads, lines)]

    def test_once(self):
        one = int(self.run_at("2026-03-01T07:00:00Z", "add", "ann", "Blue pill", "--at", "2026-03-01T08:00"))
        self.run_at("2026-03-01T07:59:59Z", "tick")
        self.assertEqual(self.sent(), [])
        self.assertEqual(self.run_at("2026-03-01T07:59:59Z", "list"),
                         f"{one}\tann\t2026-03-01T08:00:00Z\tBlue pill\twaiting\n")
        for _ in range(2):
            self.run_at("2026-03-03T08:00:00Z", "tick")
        self.assertEqual(self.sent(), [(one, "2026-03-01T08:00:00Z")])
        self.assertTrue(self.run_at("2026-03-01T08:00:00Z", "list").endswith("\tsent\n"))

    def test_remove(self):
        one = int(self.run_at("2026-03-01T07:00:00Z", "add", "ann", "Blue pill", "--at", "2026-03-01T08:00"))
        self.run_at("2026-03-01T07:00:00Z", "remove", one)
        self.run_at("2026-03-01T07:00:00Z", "remove", one, code=1)
        self.run_at("2026-03-01T09:00:00Z", "tick")
        self.assertEqual(self.sent(), [])

    def test_file_from_before_version_2(self):
        (self.folder / "reminders.json").write_text(json.dumps([
            {"id": 4, "person": "bob", "text": "Drops", "at": "2026-03-01T08:00:00Z"},
            {"id": 5, "person": "bob", "text": "Drops", "at": "2026-03-01T07:00:00Z", "sent": True}]))
        self.run_at("2026-03-01T09:00:00Z", "tick")
        self.assertEqual(self.sent(), [(4, "2026-03-01T08:00:00Z")])

    def test_wrong_use(self):
        self.run_at("2026-03-01T09:00:00Z", "add", "ann", "x", "--at", "tomorrow", code=2)
