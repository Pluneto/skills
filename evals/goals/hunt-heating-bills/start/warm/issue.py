import json
import os

from warm.house import WarmError
from warm.split import bills


def write(path, data):
    path.parent.mkdir(exist_ok=True)
    temp = path.with_name(f".{path.name}.new")
    with temp.open("w", encoding="utf-8") as out:
        json.dump(data, out, indent=1, ensure_ascii=False)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())
    os.replace(temp, path)


def as_data(bill):
    return {"flat": bill.flat, "name": bill.name, "days": bill.days, "kwh": bill.kwh, "total": str(bill.total)}


def issue(house, name):
    path = house.folder / "issued" / f"{name}.json"
    if path.exists():
        raise WarmError(f"{name} has been issued already")
    write(path, {"year": name, "bills": [as_data(bill) for bill in bills(house, name)]})
    return path
