import json
import os
from pathlib import Path


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text(encoding="utf-8"))
        self.outbox = self.path.parent / "outbox.jsonl"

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
