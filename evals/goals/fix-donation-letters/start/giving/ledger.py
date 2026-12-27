def find_donor(data, who):
    for donor in data["donors"]:
        if who and who in (donor["email"], donor["name"]):
            return donor
    return None


def donor_for(data, row):
    donor = find_donor(data, row.email or row.name)
    if donor is None:
        donor = {"id": max((d["id"] for d in data["donors"]), default=0) + 1, "name": row.name, "email": row.email}
        data["donors"].append(donor)
    return donor


def add_rows(data, rows):
    known = {(gift["donor"], gift["date"], gift["amount"]) for gift in data["gifts"]}
    added = 0
    for row in rows:
        donor = donor_for(data, row)
        key = (donor["id"], row.date, row.amount)
        if key in known:
            continue
        known.add(key)
        data["gifts"].append({"donor": donor["id"], "date": row.date, "amount": row.amount, "reference": row.reference})
        added += 1
    return added


def gifts_of(data, donor, year):
    found = [g for g in data["gifts"] if g["donor"] == donor["id"] and g["date"][:4] == str(year)]
    return sorted(found, key=lambda g: g["date"])
