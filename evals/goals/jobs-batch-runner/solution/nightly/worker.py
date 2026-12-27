import os
import subprocess
import threading
import time

from .processes import MARK, stop_run

IDLE_SECONDS = 0.2
LOOK_SECONDS = 0.5


def watch(queue, job, lease, ended):
    while not ended.wait(min(LOOK_SECONDS, lease / 4)):
        if not queue.keep(job["id"], job["run"], lease):
            stop_run(job["run"])


def run(queue, job, lease):
    ended = threading.Event()
    watcher = threading.Thread(target=watch, args=(queue, job, lease, ended), daemon=True)
    watcher.start()
    try:
        return run_command(queue, job)
    finally:
        ended.set()
        watcher.join()


def run_command(queue, job):
    environment = {**os.environ, "JOB_ID": str(job["id"]), MARK: job["run"]}
    try:
        process = subprocess.Popen(job["command"], cwd=job["folder"], env=environment, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    except OSError as error:
        queue.write_output(job["id"], f"{error}\n".encode())
        return 127
    try:
        with process.stdout:
            while data := process.stdout.read1(65536):
                queue.write_output(job["id"], data)
        return process.wait()
    except BaseException:
        stop_run(job["run"])
        raise


def work(queue, drain=False, lease=60, stopping=None):
    stopping = stopping or threading.Event()
    while not stopping.is_set():
        job = queue.claim(lease)
        if job:
            queue.finish(job["id"], job["run"], run(queue, job, lease))
        elif drain and not queue.unfinished():
            return
        else:
            time.sleep(IDLE_SECONDS)
