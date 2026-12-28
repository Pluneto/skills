import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class NightlyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def command(self, *args):
        return [sys.executable, "-m", "nightly", "--db", str(self.folder / "jobs.db"), *map(str, args)]

    def run_tool(self, *args, code=0):
        done = subprocess.run(self.command(*args), capture_output=True, text=True, timeout=60, cwd=self.folder,
                              env={**os.environ, "PYTHONPATH": str(PROJECT)})
        self.assertEqual(done.returncode, code, done.stderr)
        return done.stdout

    def add(self, *args):
        return int(self.run_tool("add", *args))

    def python(self, code, *options):
        return self.add(*options, "--", sys.executable, "-c", code)

    def show(self, job):
        return json.loads(self.run_tool("show", job))

    def test_runs_in_order(self):
        for number in range(3):
            self.python(f"open('out', 'a').write('{number}')")
        self.run_tool("work", "--drain")
        self.assertEqual((self.folder / "out").read_text(), "012")

    def test_list_and_show(self):
        good = self.add("--name", "good one", "--", "true")
        bad = self.python("import sys; sys.exit(3)", "--name", "bad one")
        self.assertEqual(self.run_tool("list"), f"{good}\tqueued\tgood one\n{bad}\tqueued\tbad one\n")
        self.run_tool("work", "--drain")
        self.assertEqual(self.run_tool("list"), f"{good}\tdone\tgood one\n{bad}\tfailed\tbad one\n")
        job = self.show(bad)
        self.assertEqual((job["exit_code"], job["command"][0]), (3, sys.executable))
        self.assertLessEqual(job["started_at"], job["finished_at"])

    def test_log(self):
        job = self.python("import os, sys; print(os.environ['JOB_ID'], flush=True); print('oops', file=sys.stderr)")
        self.run_tool("work", "--drain")
        self.assertEqual(self.run_tool("log", job), f"{job}\noops\n")

    def test_missing_program(self):
        job = self.add("--", "no-such-program")
        self.run_tool("work", "--drain")
        self.assertEqual((self.show(job)["status"], self.show(job)["exit_code"]), ("failed", 127))

    def test_unknown_job(self):
        self.run_tool("show", 9, code=2)
        self.run_tool("log", 9, code=2)
