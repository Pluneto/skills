import os
import signal
import time
from pathlib import Path

MARK = "NIGHTLY_RUN"


def of_run(token):
    mark = f"{MARK}={token}".encode()
    for folder in Path("/proc").iterdir():
        if folder.name.isdigit() and int(folder.name) != os.getpid():
            try:
                if mark in (folder / "environ").read_bytes().split(b"\0"):
                    yield int(folder.name)
            except OSError:
                continue


def stop_run(token, seconds=5):
    end = time.monotonic() + seconds
    while token and (found := list(of_run(token))) and time.monotonic() < end:
        for pid in found:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        time.sleep(0.02)
