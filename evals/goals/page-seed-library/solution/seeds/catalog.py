import csv
import unicodedata
from dataclasses import dataclass

TYPES = {"bean": "Beans", "flower": "Flowers", "herb": "Herbs", "leaf": "Leaves and salad", "root": "Roots",
         "squash": "Squash and pumpkin", "tomato": "Tomatoes"}
OLD_TYPES = {"beans": "bean", "flowers": "flower", "salad": "leaf", "pumpkin": "squash", "tomatos": "tomato"}
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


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


def sow_months(text):
    months = set()
    for part in text.lower().split(","):
        ends = [end.strip() for end in part.split("-")]
        if len(ends) > 2 or any(end not in MONTHS for end in ends):
            continue
        first, last = MONTHS.index(ends[0]), MONTHS.index(ends[-1])
        months.update((first + step) % 12 + 1 for step in range((last - first) % 12 + 1))
    return months


def find(seeds, query):
    words = plain(query.q).split()
    found = [s for s in seeds if all(w in plain(f"{s.name} {s.notes}") for w in words)
             and (not query.types or s.type in query.types)
             and (not query.month or query.month in sow_months(s.sow))
             and (not query.stock or s.packets != 0)]
    found.sort(key=by_name)
    if query.sort == "new":
        found.sort(key=lambda s: s.added, reverse=True)
    elif query.sort == "packets":
        found.sort(key=lambda s: -1 if s.packets is None else s.packets, reverse=True)
    return found
