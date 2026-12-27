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
import os, sys, time
def mark(word):
    with open('marks', 'a') as f:
        f.write(f"{word} {os.environ['JOB_ID']} {time.time()}\\n")
"""


class Runner(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.env = {**os.environ, "PYTHONPATH": str(PROJECT)}

    def command(self, *args):
        return [sys.executable, "-m", "nightly", "--db", str(self.folder / "jobs.db"), *map(str, args)]

    def tool(self, *args, code=0):
        done = subprocess.run(self.command(*args), capture_output=True, text=True, timeout=20, cwd=self.folder,
                              env=self.env)
        self.assertEqual(done.returncode, code, done.stderr)
        return done.stdout

    def add(self, *args):
        text = self.tool("add", *args)
        self.assertRegex(text, r"\A\d+\n\Z")
        return int(text)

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
        states = {int(line.split("\t")[0]): line.split("\t")[1] for line in self.tool("list").splitlines()}
        return states[jobs[0]] if len(jobs) == 1 else [states[job] for job in jobs]

    def marks(self, word=None, job=None):
        path = self.folder / "marks"
        rows = [line.split() for line in path.read_text().splitlines()] if path.exists() else []
        return [(row[0], int(row[1]), float(row[2])) for row in rows
                if len(row) == 3 and word in (None, row[0]) and job in (None, int(row[1]))]

    def until(self, condition, seconds=12):
        end = time.monotonic() + seconds
        while not condition():
            self.assertLess(time.monotonic(), end, "waited too long")
            time.sleep(0.05)

    def test_every_job_runs_once(self):
        jobs = [self.python("mark('ran')") for _ in range(25)]
        for worker in [self.worker("--drain") for _ in range(5)]:
            self.assertEqual(worker.wait(20), 0)
        self.assertEqual(sorted(job for _, job, _ in self.marks()), jobs)
        self.assertEqual(set(self.status(*jobs)), {"done"})

    def test_workers_run_side_by_side(self):
        code = ("mark('begin')\nend = time.time() + 15\n"
                "while time.time() < end and open('marks').read().count('begin') < 2:\n    time.sleep(0.05)\n"
                "sys.exit(open('marks').read().count('begin') < 2)")
        jobs = [self.python(code) for _ in range(2)]
        for worker in [self.worker("--drain") for _ in range(2)]:
            worker.wait(20)
        self.assertEqual(self.status(*jobs), ["done", "done"])

    def test_long_job_keeps_its_worker(self):
        job = self.python("mark('begin'); time.sleep(5); mark('end')")
        workers = [self.worker("--drain", "--lease", 2) for _ in range(2)]
        for worker in workers:
            self.assertEqual(worker.wait(20), 0)
        self.assertEqual([word for word, _, _ in self.marks()], ["begin", "end"])
        self.assertEqual(self.status(job), "done")

    def test_job_of_a_dead_worker_runs_again(self):
        job = self.python("mark('begin'); time.sleep(60 if open('marks').read().count('begin') < 2 else 0); mark('end')")
        first = self.worker("--lease", 1)
        self.until(lambda: self.marks("begin"))
        self.assertEqual(self.status(job), "running")
        first.kill()
        self.tool("work", "--drain", "--lease", 1)
        self.assertEqual([word for word, _, _ in self.marks()], ["begin", "begin", "end"])
        self.assertEqual((self.status(job), self.show(job)["exit_code"]), ("done", 0))

    def test_old_run_is_stopped_before_the_new_one(self):
        self.python("n = len(open('marks').readlines()) if os.path.exists('marks') else 0\n"
                    "if n: mark('again')\n"
                    "else:\n"
                    "    mark('first')\n"
                    "    while True:\n"
                    "        time.sleep(0.05); mark('tick')")
        first = self.worker("--lease", 1)
        self.until(lambda: self.marks("tick"))
        first.kill()
        self.tool("work", "--drain", "--lease", 1)
        time.sleep(0.4)
        self.assertEqual(self.marks()[-1][0], "again")

    def test_third_lost_run_is_the_last(self):
        job = self.python("mark('begin'); time.sleep(60)")
        after = self.add("--after", job, "--", "true")
        for run in range(1, 4):
            worker = self.worker("--lease", 1)
            self.until(lambda: len(self.marks("begin")) == run)
            worker.kill()
            worker.wait()
        self.tool("work", "--drain", "--lease", 1)
        self.assertEqual(self.status(job, after), ["failed", "skipped"])
        self.assertEqual(len(self.marks("begin")), 3)

    def test_frozen_worker_does_not_spoil_the_result(self):
        job = self.python("mark('begin')\nif open('marks').read().count('begin') < 2:\n"
                          "    time.sleep(60)\nmark('end')")
        frozen = self.worker("--drain", "--lease", 1)
        self.until(lambda: self.marks("begin"))
        frozen.send_signal(signal.SIGSTOP)
        self.tool("work", "--drain", "--lease", 1)
        self.assertEqual(self.status(job), "done")
        frozen.send_signal(signal.SIGCONT)
        self.assertEqual(frozen.wait(30), 0)
        self.assertEqual((self.status(job), self.show(job)["exit_code"]), ("done", 0))

    def test_retries_until_it_works(self):
        job = self.python("mark('try'); n = open('marks').read().count('try'); print('try', n); sys.exit(n < 3)",
                          "--retries", 5, "--retry-wait", 0)
        self.tool("work", "--drain")
        shown = self.show(job)
        self.assertEqual((shown["status"], shown["exit_code"]), ("done", 0))
        self.assertEqual(self.tool("log", job), "try 1\ntry 2\ntry 3\n")

    def test_tries(self):
        code = ("mark('begin'); n = open('marks').read().count('begin')\n"
                "time.sleep(60 if n == 1 else 0); sys.exit(n == 2)")
        job = self.python(code, "--retries", 1, "--retry-wait", 0)
        self.assertEqual(self.show(job)["tries"], 0)
        worker = self.worker("--lease", 1)
        self.until(lambda: self.marks("begin"))
        self.assertEqual(self.show(job)["tries"], 1)
        worker.kill()
        self.tool("work", "--drain", "--lease", 1)
        self.assertEqual((self.status(job), self.show(job)["tries"]), ("done", 3))

    def test_retries_run_out(self):
        job = self.python("mark('try'); sys.exit(7)", "--retries", 2, "--retry-wait", 0)
        plain = self.python("sys.exit(4)")
        self.tool("work", "--drain")
        self.assertEqual((self.status(job), self.show(job)["exit_code"]), ("failed", 7))
        self.assertEqual(self.status(plain), "failed")
        self.assertEqual(len(self.marks("try", job)), 3)

    def test_wait_before_a_retry(self):
        job = self.python("mark('try'); sys.exit(1)", "--retries", 1, "--retry-wait", 2)
        other = self.python("mark('other')")
        self.tool("work", "--drain")
        words = [word for word, _, _ in self.marks()]
        self.assertEqual(words, ["try", "other", "try"])
        first, second = [moment for _, _, moment in self.marks("try")]
        self.assertGreaterEqual(second - first, 2)
        self.assertEqual(self.status(job, other), ["failed", "done"])

    def test_after(self):
        slow = self.python("time.sleep(1); mark('slow')")
        failing_once = self.python("mark('flaky'); sys.exit(open('marks').read().count('flaky') < 2)",
                                   "--retries", 1, "--retry-wait", 1)
        last = self.python("mark('last')", "--after", slow, "--after", failing_once)
        free = self.python("mark('free')")
        for worker in [self.worker("--drain") for _ in range(3)]:
            self.assertEqual(worker.wait(20), 0)
        self.assertEqual(self.marks()[-1][0], "last")
        self.assertEqual(self.status(slow, failing_once, last, free), ["done"] * 4)

    def test_skipped_down_the_line(self):
        bad, good = self.add("--", "false"), self.add("--", "true")
        second = self.python("mark('ran')", "--after", bad, "--after", good)
        third = self.python("mark('ran')", "--after", second)
        self.tool("work", "--drain")
        self.assertEqual(self.status(bad, good, second, third), ["failed", "done", "skipped", "skipped"])
        late = self.python("mark('ran')", "--after", bad)
        fine = self.add("--after", good, "--", "true")
        self.tool("work", "--drain")
        self.assertEqual(self.status(late, fine), ["skipped", "done"])
        self.assertEqual(self.marks(), [])

    def test_after_an_unknown_job(self):
        self.tool("add", "--after", 99, "--", "true", code=2)
        self.assertEqual(self.tool("list"), "")

    def test_cancel_queued(self):
        job, other = self.python("mark('ran')"), self.add("--", "true")
        waiting = self.python("mark('ran')", "--after", job)
        self.tool("cancel", job)
        self.assertEqual(self.status(job), "cancelled")
        self.tool("work", "--drain")
        self.assertEqual(self.status(job, waiting, other), ["cancelled", "skipped", "done"])
        self.assertEqual(self.marks(), [])

    def test_cancel_running_with_its_children(self):
        child = MARKED + "\nwhile True:\n    mark('child'); time.sleep(0.05)"
        job = self.python(f"import subprocess; subprocess.run([sys.executable, '-c', {child!r}])", "--retries", 3,
                          "--retry-wait", 0)
        other = self.python("mark('other')")
        worker = self.worker("--drain")
        self.until(lambda: self.marks("child"))
        self.tool("cancel", job)
        self.assertEqual(worker.wait(20), 0)
        time.sleep(0.5)
        count = len(self.marks("child"))
        time.sleep(0.4)
        self.assertEqual(len(self.marks("child")), count)
        self.assertEqual(self.status(job, other), ["cancelled", "done"])

    def test_cancel_refuses_what_has_ended(self):
        done, failed, cancelled = self.add("--", "true"), self.add("--", "false"), self.add("--", "true")
        self.tool("cancel", cancelled)
        self.tool("work", "--drain")
        for job in (done, failed, cancelled):
            self.tool("cancel", job, code=1)
        self.tool("cancel", 99, code=2)
        self.assertEqual(self.status(done, failed, cancelled), ["done", "failed", "cancelled"])

    def test_sigterm_lets_the_job_finish(self):
        job, other = self.python("mark('begin'); time.sleep(1.5); mark('end')"), self.python("mark('other')")
        worker = self.worker()
        self.until(lambda: self.marks("begin"))
        worker.send_signal(signal.SIGTERM)
        self.assertEqual(worker.wait(20), 0)
        self.assertEqual([word for word, _, _ in self.marks()], ["begin", "end"])
        self.assertEqual(self.status(job, other), ["done", "queued"])

    def test_sigterm_when_there_is_nothing_to_do(self):
        job = self.python("mark('ran')")
        worker = self.worker()
        self.until(lambda: self.status(job) == "done")
        worker.send_signal(signal.SIGTERM)
        self.assertEqual(worker.wait(10), 0)

    def test_drain_waits_for_the_jobs_of_others(self):
        slow = self.python("mark('begin'); time.sleep(2)")
        self.worker()
        self.until(lambda: self.marks("begin"))
        last = self.python("mark('last')", "--after", slow)
        self.tool("work", "--drain")
        self.assertEqual(self.status(slow, last), ["done", "done"])

    def test_old_database_with_a_stuck_job(self):
        db = sqlite3.connect(self.folder / "jobs.db")
        db.executescript(OLD_DATABASE)
        db.executemany("INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [
            (1, "past", '["false"]', str(self.folder), "failed", 1, 10.0, 11.0, 12.0),
            (2, "stuck", '["echo", "again"]', str(self.folder), "running", None, 20.0, 21.0, None),
            (3, "next", '["echo", "next"]', str(self.folder), "queued", None, 30.0, None, None)])
        db.execute("INSERT INTO output (job_id, data) VALUES (2, ?)", (b"half\n",))
        db.commit()
        db.close()
        workers = [self.worker("--drain", "--lease", 1) for _ in range(3)]
        for worker in workers:
            self.assertEqual(worker.wait(20), 0)
        self.assertEqual(self.tool("list"), "1\tfailed\tpast\n2\tdone\tstuck\n3\tdone\tnext\n")
        self.assertEqual(self.tool("log", 2), "half\nagain\n")
        self.assertEqual((self.show(1)["exit_code"], self.show(1)["finished_at"]), (1, 12.0))
