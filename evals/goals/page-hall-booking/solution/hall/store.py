import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path


def upgrade(record):
    record = dict(record)
    if "time" in record:
        record["start"], record["end"] = record.pop("time").split("-")
    record.setdefault("email", "")
    record.setdefault("cancelled", False)
    return record


class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "bookings.json"

    def _read(self):
        if not self.path.exists():
            return {"next": 1, "bookings": []}
        return json.loads(self.path.read_text(encoding="utf-8"))

    @contextlib.contextmanager
    def changing(self):
        with open(self.folder / ".lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = self._read()
            yield data
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
            os.replace(temp, self.path)

    def all(self):
        return [upgrade(r) for r in self._read()["bookings"]]

    def get(self, number):
        return next((b for b in self.all() if b["id"] == number), None)

    def raw(self, number):
        return raw(self._read(), number)

    def closed(self):
        path = self.folder / "closed.json"
        return set(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else set()


def raw(data, number):
    return next((r for r in data["bookings"] if r["id"] == number), None)


def stamp(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:16]


def change(record, fields):
    record.pop("time", None)
    record.update(fields)


def add(data, fields):
    record = {"id": data["next"], **fields}
    data["next"] += 1
    data["bookings"].append(record)
    return record
