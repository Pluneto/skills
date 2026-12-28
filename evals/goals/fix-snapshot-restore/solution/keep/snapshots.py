import json
from datetime import datetime

from .files import write_whole


class Unknown(Exception):
    pass


def order(ident):
    return [int(number) for number in ident.split("-")]


class Snapshots:
    def __init__(self, root):
        self.root = root / "snapshots"

    def path(self, ident):
        return self.root / f"{ident}.json"

    def new_id(self):
        now = datetime.now().strftime("%Y%m%d-%H%M%S-1")
        newest = max(self.idents(), key=order, default=now)
        if order(newest) < order(now) or not self.path(newest).exists():
            return now
        day, clock, extra = newest.split("-")
        return f"{day}-{clock}-{int(extra) + 1}"

    def idents(self):
        return [p.stem for p in self.root.glob("*.json")]

    def save(self, ident, snapshot):
        write_whole(self.path(ident), json.dumps(snapshot, indent=1).encode())

    def load(self, ident):
        if not self.path(ident).exists():
            raise Unknown(f"no snapshot {ident}")
        try:
            return json.loads(self.path(ident).read_text())
        except ValueError:
            raise Unknown(f"snapshot {ident} was never finished") from None

    def all(self):
        idents = sorted(self.idents(), key=order)
        found = []
        for ident in idents:
            try:
                found.append((ident, self.load(ident)))
            except Unknown:
                continue
        return found

    def remove(self, ident):
        self.path(ident).unlink()

    def used(self):
        return {entry["object"] for _, snapshot in self.all() for entry in snapshot["entries"] if entry["kind"] == "file"}
