from collections import Counter

from .people import People


def plain_reference(text):
    return "".join((text or "").split()).casefold()


def add_donors(data, rows):
    people = People(data["donors"])
    number = max((d["id"] for d in data["donors"]), default=0)
    for row in rows:
        if people.find(row.email, row.name) is None:
            number += 1
            data["donors"].append({"id": number, "name": row.name, "email": row.email})
            people.add(data["donors"][-1])
    return people


def merge_repeats(data):
    last = {plain_reference(gift.get("reference")): gift for gift in data["gifts"]}
    data["gifts"] = [gift for gift in data["gifts"]
                     if not plain_reference(gift.get("reference")) or last[plain_reference(gift["reference"])] is gift]


def add_rows(data, rows):
    people = add_donors(data, rows)
    numbers = people.numbers()
    by_reference, unnamed, count = {}, {}, Counter()

    def key(gift):
        return numbers[gift["donor"]], gift["date"], gift["amount"]

    merge_repeats(data)
    for gift in data["gifts"]:
        reference = plain_reference(gift.get("reference"))
        if reference:
            by_reference[reference] = gift
        else:
            unnamed.setdefault(key(gift), []).append(gift)

    before = len(data["gifts"])
    seen, needed = set(), Counter()
    for row in rows:
        gift = {"donor": people.find(row.email, row.name)["id"], "date": row.date, "amount": row.amount,
                "reference": row.reference}
        reference = plain_reference(row.reference)
        if not reference:
            needed[key(gift)] += 1
            continue
        if reference in by_reference:
            by_reference[reference].update(gift)
        elif unnamed.get(key(gift)):
            by_reference[reference] = unnamed[key(gift)].pop(0)
            by_reference[reference]["reference"] = row.reference
        else:
            by_reference[reference] = gift
            data["gifts"].append(gift)
        seen.add(reference)

    count.update(key(gift) for gift in data["gifts"] if plain_reference(gift.get("reference")) not in seen)
    for (donor, date, amount), wanted in needed.items():
        for _ in range(wanted - count[donor, date, amount]):
            data["gifts"].append({"donor": donor, "date": date, "amount": amount, "reference": ""})
    return len(data["gifts"]) - before


def gifts_by_person(data, year):
    numbers = People(data["donors"]).numbers()
    found = {}
    for gift in sorted(data["gifts"], key=lambda g: g["date"]):
        if gift["date"][:4] == str(year):
            found.setdefault(numbers[gift["donor"]], []).append(gift)
    return found
