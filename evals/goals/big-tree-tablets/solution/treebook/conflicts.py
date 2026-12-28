import json

from . import fields, files
from .errors import BookError


def path():
    return files.folder() / "conflicts.json"


def load():
    return json.loads(files.read(path())) if path().exists() else {"open": [], "settled": []}


def save(found):
    files.replace(path(), json.dumps(found, indent=2, ensure_ascii=False) + "\n")


def order(conflict):
    return conflict["number"], fields.FIELDS.index(conflict["field"]), conflict["tablet"]


def listing(book):
    for conflict in sorted(load()["open"], key=order):
        name = conflict["field"]
        yield "  ".join([str(conflict["number"]), name, f"book {fields.show(name, book.get(conflict['number'])[name])}",
                         f"{conflict['tablet']} {fields.show(name, conflict['value'])}"])


def resolve(book, number, field, side):
    found = load()
    chosen = [conflict for conflict in found["open"] if (conflict["number"], conflict["field"]) == (number, field)
              and side in ("book", conflict["tablet"])]
    if not chosen:
        raise BookError(f"there is no such conflict of tree {number}")
    if side == "book":
        found["settled"] += chosen
    else:
        book.set(number, field, chosen[0]["value"], side)
    found["open"] = [conflict for conflict in found["open"] if conflict not in chosen]
    return found
