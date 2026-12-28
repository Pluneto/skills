import os
import sys
from pathlib import Path

from .files import alone
from .objects import Damaged, Objects
from .scan import Seen, entries
from .snapshots import Snapshots, Unknown


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.objects = Objects(self.root)
        self.snapshots = Snapshots(self.root)

    def create(self, folder):
        folder = Path(folder).resolve()
        if not folder.is_dir():
            raise Unknown(f"no folder {folder}")
        with alone(self.root):
            seen = Seen(self.root)
            found = entries(folder, self.objects, seen)
            ident = self.snapshots.new_id()
            self.snapshots.save(ident, {"folder": str(folder), "pinned": False, "entries": found})
            self.objects.save()
            seen.save()
        print(f"created {ident}")
        return 0

    def list(self):
        for ident, snapshot in self.snapshots.all():
            count = sum(entry["kind"] == "file" for entry in snapshot["entries"])
            print(f"{ident}  {count} files{' pinned' if snapshot['pinned'] else ''}")
        return 0

    def restore(self, ident, target):
        snapshot, target = self.snapshots.load(ident), Path(target)
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise Unknown(f"{target} is not empty")
        target.mkdir(parents=True, exist_ok=True)
        code = 0
        for entry in snapshot["entries"]:
            path = target / entry["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            if entry["kind"] == "folder":
                path.mkdir()
            elif entry["kind"] == "link":
                os.symlink(entry["to"], path)
            else:
                try:
                    path.write_bytes(self.objects.read(entry["object"]))
                    path.chmod(0o755 if entry["executable"] else 0o644)
                except Damaged:
                    print(f"{entry['path']}: content is missing", file=sys.stderr)
                    code = 3
        print(f"restored {ident}")
        return code

    def pin(self, ident):
        self.snapshots.load(ident)
        with alone(self.root):
            self.snapshots.save(ident, {**self.snapshots.load(ident), "pinned": True})
        print(f"pinned {ident}")
        return 0

    def forget(self, ident):
        self.snapshots.load(ident)
        with alone(self.root):
            if self.snapshots.load(ident)["pinned"]:
                raise Unknown(f"{ident} is pinned")
            self.snapshots.remove(ident)
            self.objects.remove_unused(self.snapshots.used())
        print(f"removed {ident}")
        return 0

    def prune(self, last):
        with alone(self.root):
            loose = [ident for ident, snapshot in self.snapshots.all() if not snapshot["pinned"]]
            for ident in loose[:max(len(loose) - last, 0)]:
                self.snapshots.remove(ident)
                print(f"removed {ident}")
            self.objects.remove_unused(self.snapshots.used())
        return 0

    def verify(self):
        code = 0
        for ident, snapshot in self.snapshots.all():
            for entry in snapshot["entries"]:
                if entry["kind"] == "file":
                    try:
                        self.objects.read(entry["object"])
                    except Damaged:
                        print(f"{ident} {entry['path']}")
                        code = 3
        return code

    def stats(self):
        sizes = [self.objects.size(name) for name in self.objects.names()]
        print(f"objects {len(sizes)}  bytes {sum(size or 0 for size in sizes)}")
        return 0
