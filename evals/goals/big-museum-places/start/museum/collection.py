import re
from datetime import date
from pathlib import Path

from .errors import NotFound, Refused
from .names import key, levels, natural, plain, shown, tidy
from .store import load, save


def loan_of(entry):
    loan = entry.get("loan")
    if isinstance(loan, str):
        to, _, until = loan.rpartition(" until ")
        return {"to": to, "until": until}
    return dict(loan) if loan else None


class Collection:
    def __init__(self, path):
        self.path = Path(path)

    def _names(self, data):
        names = {}
        for path in [*(p["place"] for p in data["places"]), *(o["place"] for o in data["objects"])]:
            parts, parent = levels(path), ()
            for part in parts:
                child = (*parent, part.casefold())
                names.setdefault(child, (*names.get(parent, ()), part))
                parent = child
        return names

    def _place(self, names, path):
        if key(path) not in names:
            raise NotFound(f"no place '{path}'")
        return shown(names[key(path)])

    def _capacities(self, data):
        return {key(p["place"]): p["capacity"] for p in data["places"] if p.get("capacity") is not None}

    def _used(self, data, place):
        return sum(o.get("size", 1) for o in data["objects"] if key(o["place"])[:len(place)] == place)

    def _entry(self, data, object_id):
        for entry in data["objects"]:
            if entry["id"].casefold() == object_id.strip().casefold():
                return entry
        raise NotFound(f"no object '{object_id}'")

    def _object(self, names, entry):
        return {"id": entry["id"], "title": entry["title"], "place": self._place(names, entry["place"]),
                "size": entry.get("size", 1), "loan": loan_of(entry)}

    def _sorted(self, names, entries):
        return [self._object(names, entry) for entry in sorted(entries, key=lambda entry: natural(entry["id"]))]

    def _check_room(self, data, names, target, size, source=()):
        capacities = self._capacities(data)
        for depth in range(len(target), 0, -1):
            place = target[:depth]
            if source[:depth] == place or place not in capacities:
                continue
            if self._used(data, place) + size > capacities[place]:
                raise Refused(f"no room in '{shown(names[place])}'")

    def add(self, object_id, title, place, size=1):
        data = load(self.path)
        names = self._names(data)
        object_id, title = object_id.strip(), tidy(title)
        if not object_id or not title:
            raise ValueError("an object needs a number and a title")
        if type(size) is not int or size < 1:
            raise ValueError("the size is a whole number of at least 1")
        if any(entry["id"].casefold() == object_id.casefold() for entry in data["objects"]):
            raise Refused(f"{object_id} exists already")
        place = self._place(names, place)
        self._check_room(data, names, key(place), size)
        data["objects"].append({"id": object_id, "title": title, "place": place, "size": size, "loan": None})
        save(self.path, data)

    def get(self, object_id):
        data = load(self.path)
        return self._object(self._names(data), self._entry(data, object_id))

    def find(self, text):
        data = load(self.path)
        words, start = plain(text).split(), text.strip().casefold()
        found = [entry for entry in data["objects"]
                 if words and (all(word in plain(entry["title"]) for word in words) or entry["id"].casefold().startswith(start))]
        return self._sorted(self._names(data), found)

    def move(self, object_id, place):
        data = load(self.path)
        names = self._names(data)
        entry, place = self._entry(data, object_id), self._place(names, place)
        if loan_of(entry):
            raise Refused(f"{entry['id']} is on loan")
        self._check_room(data, names, key(place), entry.get("size", 1), key(entry["place"]))
        self._keep_places(data, names)
        entry["place"] = place
        save(self.path, data)

    def lend(self, object_id, to, until):
        data = load(self.path)
        entry = self._entry(data, object_id)
        if not tidy(to) or not re.fullmatch(r"\d{4}-\d\d-\d\d", until):
            raise ValueError("a loan needs a borrower and a day")
        date.fromisoformat(until)
        if loan_of(entry):
            raise Refused(f"{entry['id']} is on loan")
        entry["loan"] = {"to": tidy(to), "until": until}
        save(self.path, data)

    def bring_back(self, object_id):
        data = load(self.path)
        entry = self._entry(data, object_id)
        if not loan_of(entry):
            raise Refused(f"{entry['id']} is not on loan")
        entry["loan"] = None
        save(self.path, data)

    def objects_in(self, place):
        data = load(self.path)
        names = self._names(data)
        inside = key(self._place(names, place))
        return self._sorted(names, [o for o in data["objects"] if key(o["place"])[:len(inside)] == inside])

    def places(self):
        data = load(self.path)
        names, capacities = self._names(data), self._capacities(data)
        return [{"place": shown(names[place]), "capacity": capacities.get(place), "used": self._used(data, place)}
                for place in sorted(names, key=lambda place: [natural(level) for level in place])]

    def _keep_places(self, data, names):
        listed = {key(p["place"]) for p in data["places"]}
        data["places"] += [{"place": shown(parts), "capacity": None} for place, parts in names.items() if place not in listed]

    def add_place(self, place, capacity=None):
        if capacity is not None and (type(capacity) is not int or capacity < 0):
            raise ValueError("the capacity is a whole number")
        data = load(self.path)
        wanted = key(place)
        for entry in data["places"]:
            if key(entry["place"]) == wanted:
                entry["capacity"] = entry.get("capacity") if capacity is None else capacity
                break
        else:
            data["places"].append({"place": shown(levels(place)), "capacity": capacity})
        save(self.path, data)

    def rename_place(self, place, name):
        data = load(self.path)
        names = self._names(data)
        old, name = key(self._place(names, place)), tidy(name)
        if not name or "/" in name:
            raise ValueError(f"'{name}' is not a name")
        new = (*old[:-1], name.casefold())
        if new != old and new in names:
            raise Refused(f"there is already a place '{shown(names[new])}'")
        self._keep_places(data, names)
        names[old] = (*names[old][:-1], name)
        for entry in [*data["places"], *data["objects"]]:
            path = key(entry["place"])
            if path[:len(old)] == old:
                entry["place"] = shown([*names[old], *names[path][len(old):]])
        save(self.path, data)

    def remove_place(self, place):
        data = load(self.path)
        names = self._names(data)
        gone = key(self._place(names, place))
        if any(path != gone and path[:len(gone)] == gone for path in names) or self._used(data, gone):
            raise Refused(f"'{shown(names[gone])}' is not empty")
        self._keep_places(data, names)
        data["places"] = [p for p in data["places"] if key(p["place"]) != gone]
        save(self.path, data)
