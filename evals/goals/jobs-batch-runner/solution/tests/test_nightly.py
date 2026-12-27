import json
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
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

    def start_worker(self, *options):
        worker = subprocess.Popen(self.command("work", *options), cwd=self.folder,
                                  env={**os.environ, "PYTHONPATH": str(PROJECT)})
        self.addCleanup(worker.wait)
        self.addCleanup(worker.kill)
        return worker

    def until(self, condition):
        end = time.monotonic() + 20
        while not condition():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.05)

    def status(self, job):
        return self.show(job)["status"]

    def test_workers_share_the_jobs(self):
        for number in range(12):
            self.python(f"open('out', 'a').write('{number} ')")
        for worker in [self.start_worker("--drain") for _ in range(3)]:
            self.assertEqual(worker.wait(60), 0)
        self.assertEqual(sorted((self.folder / "out").read_text().split(), key=int), [str(n) for n in range(12)])

    def test_dead_worker(self):
        job = self.python("import os, time; new = not os.path.exists('seen'); open('seen', 'w'); time.sleep(60 * new)")
        worker = self.start_worker("--lease", 1)
        self.until((self.folder / "seen").exists)
        worker.kill()
        self.run_tool("work", "--drain", "--lease", 1)
        self.assertEqual((self.status(job), self.show(job)["tries"]), ("done", 2))

    def test_retries_and_dependents(self):
        first = self.python("import sys; print('no'); sys.exit(1)", "--retries", 2, "--retry-wait", 0)
        second = self.add("--after", first, "--", "true")
        third = self.add("--after", second, "--", "true")
        self.run_tool("work", "--drain")
        self.assertEqual([self.status(job) for job in (first, second, third)], ["failed", "skipped", "skipped"])
        self.assertEqual((self.show(first)["tries"], self.run_tool("log", first)), (3, "no\nno\nno\n"))
        self.run_tool("add", "--after", 99, "--", "true", code=2)

    def test_cancel(self):
        job = self.python("import subprocess; subprocess.run(['sleep', '60'])")
        queued = self.add("--", "true")
        self.start_worker()
        self.until(lambda: self.status(job) == "running")
        self.run_tool("cancel", queued)
        self.run_tool("cancel", job)
        self.run_tool("cancel", job, code=1)
        self.assertEqual((self.status(job), self.status(queued)), ("cancelled", "cancelled"))

    def test_sigterm(self):
        job = self.python("import time; open('busy', 'w'); time.sleep(0.5)")
        other = self.add("--", "true")
        worker = self.start_worker()
        self.until((self.folder / "busy").exists)
        worker.send_signal(signal.SIGTERM)
        self.assertEqual(worker.wait(20), 0)
        self.assertEqual((self.status(job), self.status(other)), ("done", "queued"))

    def test_database_of_the_version_before(self):
        db = sqlite3.connect(self.folder / "jobs.db")
        db.execute("CREATE TABLE jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, command TEXT NOT NULL,"
                   "folder TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued', exit_code INTEGER,"
                   "added_at REAL NOT NULL, started_at REAL, finished_at REAL)")
        db.execute("INSERT INTO jobs VALUES (1, 'stuck', '[\"true\"]', '/', 'running', NULL, 1, 2, NULL)")
        db.commit()
        db.close()
        self.run_tool("work", "--drain")
        self.assertEqual(self.status(1), "done")
