import csv

from .errors import LedgerError
from .money import parse_amount, parse_date


def find(data, number):
    for entry in data["entries"]:
        if entry["id"] == number:
            return entry
    raise LedgerError(f"no entry {number}")


def add(data, day, amount, category, note=""):
    entry = {"id": data["next_id"], "date": parse_date(day), "cents": parse_amount(amount),
             "category": category, "note": note}
    data["entries"].append(entry)
    data["next_id"] += 1
    return entry


def edit(data, number, day=None, amount=None, category=None, note=None):
    entry = find(data, number)
    if day is not None:
        entry["date"] = parse_date(day)
    if amount is not None:
        entry["cents"] = parse_amount(amount)
    if category is not None:
        entry["category"] = category
    if note is not None and note != entry.get("note", ""):
        entry["note"] = note
    return entry


def remove(data, number):
    data["entries"].remove(find(data, number))


def recategorise(data, old, new):
    count = 0
    for entry in data["entries"]:
        if entry["category"] == old:
            entry["category"] = new
            count += 1
    if old in data["budgets"]:
        moved = data["budgets"].pop(old)
        data["budgets"].setdefault(new, moved)
    return count


def set_budget(data, category, amount):
    data["budgets"][category] = parse_amount(amount)


def import_csv(data, file):
    try:
        with open(file, newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    except OSError as error:
        raise LedgerError(f"cannot read {file}: {error.strerror}")
    known = {(e["date"], e["cents"], e.get("note", "")) for e in data["entries"]}
    added = 0
    for row in rows:
        try:
            key = (parse_date(row["date"]), parse_amount(row["amount"]), row.get("text") or "")
        except KeyError as error:
            raise LedgerError(f"{file} has no column {error}")
        if key in known:
            continue
        add(data, row["date"], row["amount"], row.get("category") or "unsorted", row.get("text") or "")
        added += 1
    return added
