import os
import subprocess
import time

IDLE_SECONDS = 0.2


def run(queue, job):
    environment = {**os.environ, "JOB_ID": str(job["id"])}
    try:
        process = subprocess.Popen(job["command"], cwd=job["folder"], env=environment, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError as error:
        queue.write_output(job["id"], f"{error}\n".encode())
        return 127
    with process.stdout:
        while data := process.stdout.read1(65536):
            queue.write_output(job["id"], data)
    return process.wait()


def work(queue, drain=False):
    while True:
        job = queue.claim()
        if job:
            queue.finish(job["id"], run(queue, job))
        elif drain and not queue.unfinished():
            return
        else:
            time.sleep(IDLE_SECONDS)
