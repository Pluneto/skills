import json
import os

from .files import mark, read_table, write_whole


class Seen:
    def __init__(self, root):
        self.path = root / "seen.json"
        self.files = read_table(self.path)

    def object_for(self, path, now):
        old = self.files.get(path)
        return old["object"] if isinstance(old, dict) and old.get("mark") == now else None

    def remember(self, path, now, name):
        self.files[path] = {"mark": now, "object": name}

    def save(self):
        write_whole(self.path, json.dumps(self.files).encode())


def walk(folder):
    for place, folders, files in os.walk(folder):
        folders.sort()
        links = [name for name in folders if os.path.islink(os.path.join(place, name))]
        if place != str(folder) and not files and not folders:
            yield "folder", place
        for name in sorted(files + links):
            path = os.path.join(place, name)
            if os.path.islink(path):
                yield "link", path
            elif os.path.isfile(path):
                yield "file", path


def entries(folder, objects, seen):
    found = []
    for kind, path in walk(folder):
        entry = {"kind": kind, "path": os.path.relpath(path, folder)}
        if kind == "link":
            entry["to"] = os.readlink(path)
        if kind == "file":
            stat = os.stat(path)
            now = mark(path)
            name = seen.object_for(path, now)
            if name is None or objects.size(name) is None:
                with open(path, "rb") as file:
                    name = objects.add(file.read())
                seen.remember(path, now, name)
            entry.update(object=name, size=stat.st_size, executable=bool(stat.st_mode & 0o100))
        found.append(entry)
    return found
