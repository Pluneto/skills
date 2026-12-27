from . import cache
from .days import last_day, nights
from .files import animals, bills

WAYS = ("adopted", "owner", "died")


def is_in_house(animal, day):
    return animal.arrived <= day and (animal.left is None or animal.left > day)


def count(folder, year):
    here = animals(folder, year)
    gone = [animal for animal in here if animal.left]
    stays = [nights(animal.arrived, animal.left) for animal in gone]
    return {
        "arrived": len(here),
        **{way: sum(animal.how == way for animal in gone) for way in WAYS},
        "house": sum(is_in_house(animal, last_day(year)) for animal in here),
        "nights": sum(nights(animal.arrived, animal.left) for animal in here),
        "stay": sum(stays) / len(stays) if stays else None,
        "costs": sum(bill.amount for bill in bills(folder, year)),
    }


def of_year(folder, year):
    numbers = cache.load(folder, year)
    if numbers is None:
        numbers = count(folder, year)
        cache.save(folder, year, numbers)
    return numbers


def of_purposes(folder, year):
    found = {}
    for bill in bills(folder, year):
        found[bill.what] = found.get(bill.what, 0) + bill.amount
    return found


def of_kinds(folder, year):
    here = animals(folder, year)
    kinds = {animal.number: animal.kind for animal in here}
    found = {}
    for animal in here:
        row = found.setdefault(animal.kind, {"arrived": 0, "nights": 0, "costs": 0})
        row["arrived"] += 1
        row["nights"] += nights(animal.arrived, animal.left)
    general = 0
    for bill in bills(folder, year):
        kind = kinds.get(bill.number.split("/")[-1])
        if kind:
            found[kind]["costs"] += bill.amount
        else:
            general += bill.amount
    return found, general
