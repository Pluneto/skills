import json
import os


class Seen:
    def __init__(self, root):
        self.path = root / "seen.json"
        self.files = json.loads(self.path.read_text()) if self.path.exists() else {}

    @staticmethod
    def mark(stat):
        return [stat.st_size, int(stat.st_mtime)]

    def object_for(self, path, stat):
        old = self.files.get(str(path))
        return old["object"] if old and old["mark"] == self.mark(stat) else None

    def remember(self, path, stat, name):
        self.files[str(path)] = {"mark": self.mark(stat), "object": name}

    def save(self):
        self.path.write_text(json.dumps(self.files))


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
            name = seen.object_for(path, stat)
            if name is None:
                with open(path, "rb") as file:
                    name = objects.add(file.read())
                seen.remember(path, stat, name)
            entry.update(object=name, size=stat.st_size, executable=bool(stat.st_mode & 0o100))
        found.append(entry)
    return found
