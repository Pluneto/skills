import hashlib
import json
import zlib


class Damaged(Exception):
    pass


class Objects:
    def __init__(self, root):
        self.root = root / "objects"
        self.index_path = root / "index.json"
        self.index = json.loads(self.index_path.read_text()) if self.index_path.exists() else {}

    def path(self, name):
        return self.root / name[:2] / name[2:]

    def names(self):
        return [p.parent.name + p.name for p in self.root.glob("??/*")]

    def add(self, content):
        name = hashlib.sha256(content).hexdigest()
        if name not in self.index:
            path = self.path(name)
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(zlib.compress(content))
            self.index[name] = len(content)
        return name

    def read(self, name):
        try:
            return zlib.decompress(self.path(name).read_bytes())
        except (OSError, zlib.error):
            raise Damaged(name) from None

    def remove_unused(self, used):
        for name in self.names():
            if name not in used:
                self.path(name).unlink()

    def save(self):
        self.index_path.write_text(json.dumps(self.index))
