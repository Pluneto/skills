from . import report, store
from .errors import ShopError


def load():
    return store.read_json("locked.json", {})


def check(*days):
    locked = load()
    for month in sorted({day[:7] for day in days}):
        if month in locked:
            raise ShopError(f"{month} is locked")


def lock(month):
    locked = load()
    if month in locked:
        raise ShopError(f"{month} is locked already")
    if month >= store.today().isoformat()[:7]:
        raise ShopError(f"{month} is not over yet")
    locked[month] = report.make(month)
    store.write_json("locked.json", locked)


def unlock(month):
    locked = load()
    if month not in locked:
        raise ShopError(f"{month} is not locked")
    if month != max(locked):
        raise ShopError(f"only {max(locked)} can be unlocked, it is the latest")
    del locked[month]
    store.write_json("locked.json", locked)


def current(month):
    return load().get(month) or report.make(month)


def months(entries):
    locked = load()
    for month in sorted({entry["day"][:7] for entry in entries} | set(locked)):
        yield month, month in locked
