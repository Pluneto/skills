from . import store
from .errors import ShopError
from .forms import by_name, round_half_up


def load():
    people = store.read_json("people.json", [])
    for person in people:
        if "rates" not in person:
            person["rates"] = [{"from": "2000-01-01", "cents": round_half_up(str(person.pop("rate", 0) * 100))}]
        person.setdefault("badge", None)
    return people


def save(people):
    store.write_json("people.json", people)


def find(people, name):
    for person in people:
        if person["name"].casefold() == name.casefold():
            return person
    raise ShopError(f"nobody is called {name}")


def by_badge(people, badge):
    for person in people:
        if badge and person["badge"] == badge:
            return person
    return None


def check_new(people, name=None, badge=None):
    if name is not None and any(p["name"].casefold() == name.casefold() for p in people):
        raise ShopError(f"{name} is there already")
    if badge and by_badge(people, badge):
        raise ShopError(f"badge {badge} belongs to {by_badge(people, badge)['name']}")


def add(people, name, cents, badge):
    check_new(people, name, badge)
    people.append({"name": name, "badge": badge, "rates": [{"from": "2000-01-01", "cents": cents}]})


def set_rate(person, cents, day):
    rates = [rate for rate in person["rates"] if rate["from"] != day.isoformat()]
    person["rates"] = sorted([*rates, {"from": day.isoformat(), "cents": cents}], key=lambda rate: rate["from"])


def rate_on(person, day):
    valid = [rate for rate in person["rates"] if rate["from"] <= day]
    return (valid[-1] if valid else person["rates"][0])["cents"]


def in_order(people):
    return sorted(people, key=lambda person: by_name(person["name"]))
