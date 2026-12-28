import json
from datetime import datetime


class Unknown(Exception):
    pass


class Snapshots:
    def __init__(self, root):
        self.root = root / "snapshots"

    def path(self, ident):
        return self.root / f"{ident}.json"

    def new_id(self):
        now, extra = datetime.now().strftime("%Y%m%d-%H%M%S"), 1
        while self.path(f"{now}-{extra}").exists():
            extra += 1
        return f"{now}-{extra}"

    def save(self, ident, snapshot):
        self.root.mkdir(parents=True, exist_ok=True)
        self.path(ident).write_text(json.dumps(snapshot, indent=1))

    def load(self, ident):
        if not self.path(ident).exists():
            raise Unknown(f"no snapshot {ident}")
        return json.loads(self.path(ident).read_text())

    def all(self):
        idents = sorted((p.stem for p in self.root.glob("*.json")), key=lambda i: [int(n) for n in i.split("-")])
        return [(ident, self.load(ident)) for ident in idents]

    def remove(self, ident):
        self.path(ident).unlink()

    def used(self):
        return {entry["object"] for _, snapshot in self.all() for entry in snapshot["entries"] if entry["kind"] == "file"}
