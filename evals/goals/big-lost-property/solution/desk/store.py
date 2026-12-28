import contextlib
import fcntl
import json
import os
from pathlib import Path

from desk.rules import today

OLD_STATES = {"in": "here", "out": "returned"}


def upgrade(record):
    item = dict(record)
    if "status" in item:
        item["state"] = OLD_STATES[item.pop("status")]
    item.setdefault("valuable", False)
    item.setdefault("private", "")
    item["history"] = [dict(entry) for entry in item.get("history", [])]
    return item


def note(item, day, did, by):
    item["history"].append({"on": day.isoformat(), "did": did, "by": by})


class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.path = self.folder / "desk.json"

    def read(self):
        from desk.claims import settle
        data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {"next": 1, "items": []}
        settle(data, today())
        return data

    @contextlib.contextmanager
    def changing(self):
        with open(self.folder / ".lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = self.read()
            yield data
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
            os.replace(temp, self.path)

    def items(self):
        return [upgrade(record) for record in self.read()["items"]]

    def claims(self):
        return self.read()["claims"]

    def item(self, number):
        return next((item for item in self.items() if item["id"] == number), None)

    def users(self):
        path = self.folder / "users.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def put(data, item):
    for place, record in enumerate(data["items"]):
        if record["id"] == item["id"]:
            data["items"][place] = item
            return
    data["items"].append(item)
