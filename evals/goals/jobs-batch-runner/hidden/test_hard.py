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
OLD_DATABASE = """
CREATE TABLE jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, command TEXT NOT NULL,
    folder TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued', exit_code INTEGER, added_at REAL NOT NULL,
    started_at REAL, finished_at REAL);
CREATE TABLE output (id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER NOT NULL REFERENCES jobs(id),
    data BLOB NOT NULL);
"""
MARKED = """
import os, signal, subprocess, sys, time
def mark(word):
    with open('marks', 'a') as f:
        f.write(f"{word}\\n")
def count(word):
    return open('marks').read().split().count(word) if os.path.exists('marks') else 0
"""


class HardRunner(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.env = {**os.environ, "PYTHONPATH": str(PROJECT)}

    def command(self, *args):
        return [sys.executable, "-m", "nightly", "--db", str(self.folder / "jobs.db"), *map(str, args)]

    def tool(self, *args, code=0, msg=None):
        done = subprocess.run(self.command(*args), capture_output=True, timeout=60, cwd=self.folder, env=self.env)
        self.assertEqual(done.returncode, code, (done.stderr, msg))
        return done.stdout

    def add(self, *args):
        return int(self.tool("add", *args))

    def python(self, code, *options):
        return self.add("--name", "test", *options, "--", sys.executable, "-c", MARKED + code)

    def worker(self, *options):
        worker = subprocess.Popen(self.command("work", *options), cwd=self.folder, env=self.env)
        self.addCleanup(worker.wait)
        self.addCleanup(worker.kill)
        return worker

    def show(self, job):
        return json.loads(self.tool("show", job))

    def status(self, *jobs):
        return [self.show(job)["status"] for job in jobs]

    def marks(self):
        path = self.folder / "marks"
        return path.read_text().split() if path.exists() else []

    def until(self, condition, what):
        end = time.monotonic() + 40
        while not condition():
            self.assertLess(time.monotonic(), end, what)
            time.sleep(0.05)

    def assert_stopped(self, word, reason):
        self.until(lambda: self.is_quiet(word), reason)

    def is_quiet(self, word):
        before = self.marks().count(word)
        time.sleep(0.5)
        return self.marks().count(word) == before

    def test_oldest_job_that_can_start_goes_first(self):
        first = self.python("mark('one')")
        slow = self.python("mark('two'); sys.exit(count('two') < 2)", "--retries", 1, "--retry-wait", 0)
        third = self.python("mark('three')", "--after", slow)
        self.python("mark('four')", "--after", first, "--after", third)
        self.python("mark('five')")
        self.tool("work", "--drain")
        self.assertEqual(self.marks(), ["one", "two", "two", "three", "four", "five"],
                         "'runs jobs, the oldest one that can start first'")

    def test_cancel_while_waiting_for_a_retry(self):
        job = self.python("mark('try'); sys.exit(3)", "--retries", 5, "--retry-wait", 2)
        after = self.python("mark('after')", "--after", job)
        worker = self.worker("--drain")
        self.until(lambda: self.marks() and self.status(job) == ["queued"], "a failed job waits for its retry")
        self.tool("cancel", job)
        self.assertEqual(worker.wait(60), 0)
        self.assertEqual((self.status(job, after), self.marks()), (["cancelled", "skipped"], ["try"]),
                         "'a queued job becomes `cancelled`' and 'If one ends any other way the job becomes `skipped`'")
        self.assertEqual(self.show(job)["exit_code"], 3, "'`exit_code` is the one of the last run that ended by itself'")

    def test_cancel_when_the_worker_is_dead(self):
        job = self.python("while True:\n    mark('tick'); time.sleep(0.05)")
        worker = self.worker("--lease", 2)
        self.until(self.marks, "the job didn't start")
        worker.kill()
        worker.wait()
        self.tool("cancel", job)
        reason = "'a running one too, and its processes are stopped, children too, within a few seconds'"
        self.assert_stopped("tick", reason)
        self.tool("work", "--drain", "--lease", 1)
        self.assertEqual((self.status(job), self.is_quiet("tick")), (["cancelled"], True), reason)

    def test_cancel_a_job_that_does_not_want_to_stop(self):
        child = MARKED + "\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nwhile True:\n    mark('child'); time.sleep(0.05)"
        job = self.python("signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                          f"subprocess.Popen([sys.executable, '-c', {child!r}], start_new_session=True)\n"
                          "while True:\n    mark('parent'); time.sleep(0.05)")
        other = self.python("mark('other')")
        worker = self.worker("--drain")
        self.until(lambda: {"child", "parent"} <= set(self.marks()), "the job didn't start")
        self.tool("cancel", job)
        self.assertEqual(worker.wait(60), 0)
        reason = "'its processes are stopped, children too, within a few seconds'"
        self.assertTrue(self.is_quiet("child") and self.is_quiet("parent"), reason)
        self.assertEqual((self.status(job, other), self.show(job)["exit_code"]), (["cancelled", "done"], None), reason)

    def test_sigterm_with_a_retry_to_come(self):
        job = self.python("mark('try'); time.sleep(1); sys.exit(count('try') < 2)", "--retries", 1, "--retry-wait", 0)
        worker = self.worker()
        self.until(self.marks, "the job didn't start")
        worker.send_signal(signal.SIGTERM)
        worker.send_signal(signal.SIGTERM)
        self.assertEqual(worker.wait(60), 0)
        self.assertEqual((self.marks(), self.status(job)), (["try"], ["queued"]),
                         "'On SIGTERM a worker finishes its current job, starts no other and exits with 0'")
        self.tool("work", "--drain")
        self.assertEqual((self.marks(), self.status(job)), (["try", "try"], ["done"]), "'tried again up to N times'")

    def test_output_of_a_lost_run_is_kept(self):
        job = self.python("mark('run'); n = count('run')\n"
                          "sys.stdout.buffer.write(b'run %d \\xff\\x00\\n' % n); sys.stdout.flush()\n"
                          "time.sleep(60 if n < 2 else 0); print('end', file=sys.stderr)")
        worker = self.worker("--lease", 1)
        self.until(lambda: self.tool("log", job), "'everything the job wrote'")
        worker.kill()
        self.tool("work", "--drain", "--lease", 1)
        self.assertEqual(self.tool("log", job), b"run 1 \xff\x00\nrun 2 \xff\x00\nend\n",
                         "'everything the job wrote [...] in the order it was written. Nothing is ever thrown away'")

    def test_job_after_one_that_was_skipped(self):
        first = self.add("--", "true")
        self.tool("cancel", first)
        second = self.python("mark('ran')", "--after", first)
        self.tool("work", "--drain")
        third = self.python("mark('ran')", "--after", second)
        self.tool("work", "--drain")
        self.assertEqual((self.status(first, second, third), self.marks()), (["cancelled", "skipped", "skipped"], []),
                         "'and so do the jobs waiting for it'")
        self.tool("cancel", second, code=1, msg="'A job that has ended is refused'")

    def test_everybody_opens_the_old_database_at_once(self):
        db = sqlite3.connect(self.folder / "jobs.db")
        db.executescript(OLD_DATABASE)
        for name in ("stuck", "queued"):
            db.execute("INSERT INTO jobs (name, command, folder, status, added_at, started_at) VALUES (?, ?, ?, ?, 1, 2)",
                       (name, json.dumps([sys.executable, "-c", MARKED + f"mark('{name}')"]), str(self.folder),
                        "running" if name == "stuck" else name))
        db.commit()
        db.close()
        commands = [("work", "--drain"), ("list",), ("add", "--name", "new", "--", "true"), ("work", "--drain")] * 3
        running = [subprocess.Popen(self.command(*args), cwd=self.folder, env=self.env, stdout=subprocess.PIPE, text=True)
                   for args in commands]
        printed = [process.communicate(timeout=60)[0] for process in running]
        reason = "'Databases we have, with stuck jobs in them, must work without repairs'"
        self.assertEqual([process.returncode for process in running], [0] * 12, reason)
        self.tool("work", "--drain")
        self.assertEqual(sorted(int(text) for text in printed[2::4]), [3, 4, 5], "'prints its id, only the id'")
        self.assertEqual((sorted(self.marks()), self.status(1, 2, 3, 4, 5)), (["queued", "stuck"], ["done"] * 5), reason)
