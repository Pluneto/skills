import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .errors import LedgerError


def path():
    return Path(os.environ.get("LEDGER_FILE", "ledger.json"))


@contextmanager
def locked():
    lock = path().with_name(path().name + ".lock")
    with open(lock, "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def load():
    if not path().exists():
        return {"version": 1, "next_id": 1, "entries": [], "budgets": {}}
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
    except ValueError as error:
        raise LedgerError(f"{path()} is not a ledger: {error}")
    if data.get("version", 1) > 1:
        raise LedgerError(f"{path()} was written by a newer ledger")
    data.setdefault("next_id", max((e["id"] for e in data["entries"]), default=0) + 1)
    data.setdefault("budgets", {})
    return data


def mode():
    return path().stat().st_mode & 0o777 if path().exists() else 0o600


def write(target, data, permissions):
    handle, temp = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(data, out, indent=2, ensure_ascii=False)
            out.write("\n")
        os.chmod(temp, permissions)
        os.replace(temp, target)
    except BaseException:
        os.unlink(temp)
        raise


def save(data):
    write(path(), data, mode())
