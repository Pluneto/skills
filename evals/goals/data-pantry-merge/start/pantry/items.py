from .store import PantryError


def get(items, name):
    if name not in items:
        raise PantryError(f"there is no {name}")
    return items[name]


def buy(items, name, amount, unit=None):
    item = items.setdefault(name, {"qty": 0})
    item["qty"] += amount
    if unit is not None:
        item["unit"] = unit


def use(items, name, amount):
    item = get(items, name)
    item["qty"] = max(0, item["qty"] - amount)


def count(items, name, amount):
    items.setdefault(name, {})["qty"] = amount


def place(items, name, where):
    get(items, name)["place"] = where


def set_min(items, name, amount):
    get(items, name)["min"] = amount


def rename(items, name, new):
    get(items, name)
    if new in items:
        raise PantryError(f"there is {new} already")
    items[new] = items.pop(name)


def remove(items, name):
    get(items, name)
    del items[name]


def listing(items):
    for name in sorted(items):
        item = items[name]
        text = f"{name}: {item['qty']}"
        if item.get("unit"):
            text += f" {item['unit']}"
        if item.get("place"):
            text += f" ({item['place']})"
        yield text


def shopping(items):
    for name in sorted(items):
        missing = items[name].get("min", 0) - items[name]["qty"]
        if missing > 0:
            yield f"{name}: {missing}"
