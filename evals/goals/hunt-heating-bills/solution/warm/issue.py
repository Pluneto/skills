import json
import os
from decimal import Decimal

from warm.house import WarmError
from warm.split import OWNER, bills


def write_text(path, text):
    path.parent.mkdir(exist_ok=True)
    temp = path.with_name(f".{path.name}.new")
    with temp.open("w", encoding="utf-8") as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temp, path)


def write(path, data):
    write_text(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def as_data(bill):
    return {"flat": bill.flat, "name": bill.name, "days": bill.days, "kwh": bill.kwh, "total": str(bill.total)}


def issue(house, name):
    path = house.folder / "issued" / f"{name}.json"
    if path.exists():
        raise WarmError(f"{name} has been issued already")
    write(path, {"year": name, "bills": [as_data(bill) for bill in bills(house, name)]})
    return path


def newest(house, name):
    """The last file that was sent out for a year, and where the next one goes."""
    path, number = house.folder / "issued" / f"{name}.json", 1
    if not path.exists():
        raise WarmError(f"{name} was never issued")
    while True:
        number += 1
        following = path.with_name(f"{name}-{number}.json")
        if not following.exists():
            return path, following
        path = following


def signed(amount):
    return f"{amount:+}" if amount else "0.00"


def correct(house, name):
    """The lines to print; keeps the right bills if a total was wrong."""
    letter, path = newest(house, name)
    right = bills(house, name)
    old = {(bill["flat"], bill["name"]): Decimal(bill["total"]) for bill in json.loads(letter.read_text(encoding="utf-8"))["bills"]}
    new = {(bill.flat, bill.name): bill.total for bill in right}
    nothing = Decimal("0.00")
    change = {who: new.get(who, nothing) - old.get(who, nothing) for who in {**new, **old}}
    if not any(change.values()):
        return ["nothing to correct"]
    back = [(flat, who, str(-amount).replace(".", ","))
            for (flat, who), amount in change.items() if amount < 0 and who != OWNER]
    write_text(path.with_suffix(".csv"), "".join(";".join(line) + "\n" for line in [("flat", "name", "amount"), *back]))
    write(path, {"year": name, "corrects": letter.name, "bills": [{**as_data(bill), "difference": signed(change[bill.flat, bill.name])} for bill in right]})
    lines = [f"{flat}  {who}  {old.get((flat, who), nothing)} -> {new.get((flat, who), nothing)}  {signed(amount)}"
             for (flat, who), amount in change.items() if amount]
    before, after = sum(old.values(), nothing), sum(new.values(), nothing)
    return [*lines, f"sum  {before} -> {after}  {signed(after - before)}"]
