import fcntl
import hashlib
import json
import os
import tempfile
from contextlib import contextmanager


def write_whole(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, draft = tempfile.mkstemp(dir=path.parent, prefix=".draft-")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(draft, path)
    except BaseException:
        os.unlink(draft)
        raise


def checksum(table):
    return hashlib.sha256(json.dumps(table).encode()).hexdigest()


def read_table(path):
    try:
        saved = json.loads(path.read_text())
        return saved["table"] if saved["checksum"] == checksum(saved["table"]) else {}
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return {}


def write_table(path, table):
    write_whole(path, json.dumps({"checksum": checksum(table), "table": table}).encode())


def mark(path):
    stat = os.stat(path)
    return [stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]


@contextmanager
def alone(root):
    root.mkdir(parents=True, exist_ok=True)
    with open(root / "lock", "w") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield
