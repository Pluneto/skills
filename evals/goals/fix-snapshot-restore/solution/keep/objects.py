import hashlib
import json
import re
import zlib
from functools import cached_property

from .files import mark, read_table, write_whole


class Damaged(Exception):
    pass


class Objects:
    def __init__(self, root):
        self.root = root / "objects"
        self.index_path = root / "index.json"

    @cached_property
    def index(self):
        return read_table(self.index_path)

    def path(self, name):
        return self.root / name[:2] / name[2:]

    def names(self):
        found = (p.parent.name + p.name for p in self.root.glob("??/*"))
        return [name for name in found if re.fullmatch("[0-9a-f]{64}", name)]

    def add(self, content):
        name = hashlib.sha256(content).hexdigest()
        if self.size(name) is None:
            write_whole(self.path(name), zlib.compress(content))
            self.index[name] = {"mark": mark(self.path(name)), "size": len(content)}
        return name

    def read(self, name):
        try:
            content = zlib.decompress(self.path(name).read_bytes())
        except (OSError, zlib.error):
            raise Damaged(name) from None
        if hashlib.sha256(content).hexdigest() != name:
            raise Damaged(name)
        return content

    def size(self, name):
        try:
            now = mark(self.path(name))
            known = self.index.get(name)
            if not isinstance(known, dict) or known.get("mark") != now:
                known = self.index[name] = {"mark": now, "size": len(self.read(name))}
            return known["size"]
        except (OSError, Damaged):
            self.index.pop(name, None)
            return None

    def remove_unused(self, used):
        for name in self.names():
            if name not in used:
                self.path(name).unlink()
                self.index.pop(name, None)
        for draft in self.root.glob("??/.draft-*"):
            draft.unlink()
        self.save()

    def save(self):
        write_whole(self.index_path, json.dumps(self.index).encode())
