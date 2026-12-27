import json

from . import conflicts, fields, files, tablet
from .errors import BookError

KEYS = {"species": "species", "street": "street", "height": "height_cm", "girth": "girth_cm", "checked": "checked",
        "felled": "felled", "note": "note"}
EMPTY = (None, "")


def load_json(path):
    try:
        data = json.loads(files.read(path))
    except ValueError as error:
        raise BookError(f"not JSON: {error}")
    if not isinstance(data, dict):
        raise BookError("not a tree")
    return data


def values_of(data, new=False):
    values = {}
    for name, key in KEYS.items():
        value = data.get(key)
        if name in ("height", "girth"):
            if value is not None and (not isinstance(value, (int, float)) or isinstance(value, bool)):
                raise BookError(f"{key} is not a number")
            if name == "height" and value is not None:
                value = int((value + 5) // 10)
            elif value is not None and value != int(value):
                raise BookError(f"{key} is not a whole number")
        elif value is not None and not isinstance(value, str):
            raise BookError(f"{key} is not text")
        elif name in fields.DAYS and value is not None:
            value = fields.parse_day(value) if value.strip() else None
        if name in ("species", "street") and not new and not (value or "").strip():
            values[name] = ""
        else:
            values[name] = fields.check(name, value)
    return values


def for_file(name, value):
    return value * 10 if name == "height" and value is not None else value


class Sync:
    def __init__(self, book, folder):
        self.book, self.folder = book, folder
        self.packed = load_json(folder / "packed.json")
        self.name = self.packed["tablet"]
        self.base = self.packed.get("trees") or {}
        self.agreed = {}
        self.known = conflicts.load()
        self.open = []
        self.keys = json.loads(files.read(files.folder() / "keys.json")) if (files.folder() / "keys.json").exists() else {}
        self.writes, self.removes = {}, []
        self.problems, self.new = [], 0
        self.in_book, self.on_tablet = set(), set()

    def run(self):
        for path in sorted(self.folder.glob("tree-*.json")):
            self.one(path)
        for path in sorted(self.folder.glob("new-*.json")):
            self.one(path)
        streets = {street.casefold() for street in self.packed["streets"]}
        for number, tree in sorted(self.book.trees.items()):
            path = self.folder / tablet.file_name(number)
            if tree["street"].casefold() in streets and not tree["felled"] and not path.exists() and path not in self.writes:
                self.agreed[str(number)] = tablet.for_tablet(tree)
                self.writes[path] = {"id": number, **self.agreed[str(number)]}
                self.on_tablet.add(number)

    def one(self, path):
        data = {}
        try:
            data = load_json(path)
            new = data.get("id") is None
            values = values_of(data, new)
            number = self.keys.get(data.get("key")) if new else data["id"]
            if new and number is None:
                self.add(path, data, values)
            elif type(number) is not int or number not in self.book.trees:
                raise BookError(f"there is no tree {number}")
            else:
                self.merge(path, data, values, number)
        except BookError as error:
            self.problems.append(f"{path.name}: {error}")
            self.keep(path.stem.removeprefix("tree-").lstrip("0"))

    def keep(self, number):
        if number in self.base:
            self.agreed[number] = self.base[number]
        self.open += [c for c in self.known["open"] if c["tablet"] == self.name and str(c["number"]) == number]

    def add(self, path, data, values):
        number = self.book.add(values, self.name)
        self.keys[data.get("key")] = number
        self.new += 1
        self.removes.append(path)
        if not values["felled"]:
            self.agreed[str(number)] = tablet.for_tablet(self.book.trees[number])
            self.writes[self.folder / tablet.file_name(number)] = {**data, "id": number}

    def merge(self, path, data, values, number):
        tree = self.book.trees[number]
        base = values_of(self.base.get(str(number), {}))
        if tree["felled"]:
            self.take(number, "note", self.outcome(number, "note", base, values)[0])
            self.remove(path, number)
            return
        found, clashes = {}, []
        for name in fields.FIELDS:
            if name == "felled":
                continue
            found[name], clash = self.outcome(number, name, base, values)
            if clash:
                clashes.append({"tablet": self.name, "number": number, "field": name, "value": values[name]})
            else:
                self.take(number, name, found[name])
        if values["felled"]:
            self.take(number, "felled", values["felled"])
            self.remove(path, number)
            return
        self.open += clashes
        unsettled = [clash["field"] for clash in clashes]
        self.agreed[str(number)] = {key: for_file(name, base[name] if name in unsettled else tree[name])
                                    for name, key in KEYS.items()}
        written = {KEYS[name]: for_file(name, value) for name, value in found.items()
                   if name not in unsettled and (value or None) != (values[name] or None)}
        target = self.folder / tablet.file_name(number)
        if written or path != target:
            self.on_tablet.add(number)
            self.writes[target] = {**data, "id": number, **written}
            if path != target:
                self.removes.append(path)

    def settled(self, number, name, value):
        return {"tablet": self.name, "number": number, "field": name, "value": value} in self.known["settled"]

    def outcome(self, number, name, base, values):
        old, book, new = (side[name] or None for side in (base, self.book.trees[number], values))
        kept = self.book.trees[number][name]
        if new in (None, old, book) or self.settled(number, name, values[name]):
            return kept, False
        if book == old:
            return new, False
        if name == "checked" and book:
            return max(book, new), False
        if name == "note" and book:
            return max((book, new), key=len) if book in new or new in book else f"{book} / {new}", False
        return kept, True

    def take(self, number, name, value):
        if self.book.set(number, name, value, self.name):
            self.in_book.add(number)

    def remove(self, path, number):
        self.removes.append(path)
        self.on_tablet.add(number)

    def save(self):
        self.book.save()
        files.replace(files.folder() / "keys.json", json.dumps(self.keys, indent=2, ensure_ascii=False) + "\n")
        conflicts.save({"open": [c for c in self.known["open"] if c["tablet"] != self.name] + self.open,
                        "settled": [c for c in self.known["settled"] if c["tablet"] != self.name]})
        for path, data in self.writes.items():
            tablet.write_json(path, data)
        for path in self.removes:
            path.unlink(missing_ok=True)
        tablet.write_json(self.folder / "packed.json", {**self.packed, "trees": self.agreed})

    def summary(self):
        return (f"{self.name}: book {len(self.in_book)}, tablet {len(self.on_tablet)}, new {self.new}, "
                f"conflicts {len(self.open)}")
