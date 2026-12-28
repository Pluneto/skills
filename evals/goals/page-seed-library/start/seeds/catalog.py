import csv
import unicodedata
from dataclasses import dataclass

TYPES = {"bean": "Beans", "flower": "Flowers", "herb": "Herbs", "leaf": "Leaves and salad", "root": "Roots",
         "squash": "Squash and pumpkin", "tomato": "Tomatoes"}
OLD_TYPES = {"beans": "bean", "flowers": "flower", "salad": "leaf", "pumpkin": "squash", "tomatos": "tomato"}


@dataclass(frozen=True)
class Seed:
    id: int
    name: str
    type: str
    sow: str
    packets: int | None
    added: str
    notes: str


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = [{k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(file)]
    return [Seed(int(row["id"]), row["name"], row["type"].lower(), row["sow"],
                 int(row["packets"]) if row["packets"] else None, row["added"], row["notes"])
            for row in rows if row["id"]]


def plain(text):
    split = unicodedata.normalize("NFKD", text)
    return "".join(c for c in split if not unicodedata.combining(c)).casefold()


def by_name(seed):
    return plain(seed.name), seed.id


def read_type(text):
    text = text.strip().lower()
    text = OLD_TYPES.get(text, text)
    return text if text in TYPES else ""


def find(seeds, q="", type=""):
    words = plain(q).split()
    kind = read_type(type)
    found = [s for s in seeds if all(w in plain(f"{s.name} {s.notes}") for w in words)
             and (not kind or s.type == kind)]
    return sorted(found, key=by_name)
