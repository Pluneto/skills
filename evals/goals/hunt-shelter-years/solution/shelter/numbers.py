from .days import last_day, nights, of_year

WAYS = ("adopted", "owner", "died")


def is_in_house(animal, day):
    return animal.arrived <= day and (animal.left is None or animal.left > day)


def is_in(day, period):
    return day is not None and period[0] <= day <= period[1]


def count(records, year):
    period = of_year(year)
    gone = [animal for animal in records.animals if is_in(animal.left, period)]
    stays = [nights(animal.arrived, animal.left) for animal in gone]
    return {
        "arrived": sum(is_in(animal.arrived, period) for animal in records.animals),
        **{way: sum(animal.how == way for animal in gone) for way in WAYS},
        "house": sum(is_in_house(animal, last_day(year)) for animal in records.animals),
        "nights": sum(nights(animal.arrived, animal.left, period) for animal in records.animals),
        "stay": sum(stays) / len(stays) if stays else None,
        "costs": sum(bill.amount for bill in records.bills if is_in(bill.day, period)),
    }


def of_purposes(records, year):
    found = {}
    for bill in records.bills:
        if is_in(bill.day, of_year(year)):
            found[bill.what] = found.get(bill.what, 0) + bill.amount
    return found


def of_kinds(records, period):
    found, general = {}, 0

    def row(kind):
        return found.setdefault(kind, {"arrived": 0, "nights": 0, "costs": 0})

    for animal in records.animals:
        count = nights(animal.arrived, animal.left, period)
        arrived = is_in(animal.arrived, period)
        if count or arrived:
            row(animal.kind)["arrived"] += arrived
            row(animal.kind)["nights"] += count
    for bill in records.bills:
        if is_in(bill.day, period):
            if bill.animal:
                row(bill.animal.kind)["costs"] += bill.amount
            else:
                general += bill.amount
    return found, general
