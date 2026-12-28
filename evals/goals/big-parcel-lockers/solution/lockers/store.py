import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text(encoding="utf-8"))
        self.outbox = self.path.parent / "outbox.jsonl"

    def fresh(self):
        return Store(self.path)

    @contextmanager
    def changing(self):
        with open(self.path.with_suffix(".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield self.fresh()

    @property
    def parcels(self):
        return self.data["parcels"]

    @property
    def lockers(self):
        return sorted(self.data["lockers"], key=lambda locker: locker["number"])

    @property
    def zone(self):
        return self.data.get("zone", "America/Halifax")

    def save(self):
        draft = self.path.with_suffix(".tmp")
        draft.write_text(json.dumps(self.data, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(draft, self.path)
