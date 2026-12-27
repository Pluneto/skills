def by_place(gauges):
    """{place: {day: mm}}, the mean of the gauges that measured that day."""
    amounts = {}
    for gauge in gauges.values():
        days = amounts.setdefault(gauge["place"], {})
        for day, entry in gauge["days"].items():
            days.setdefault(day, []).append(entry["mm"])
    return {place: {day: sum(found) / len(found) for day, found in sorted(days.items())} for place, days in sorted(amounts.items())}


def months(gauges, year):
    """(place, month, mm, number of days)"""
    for place, days in by_place(gauges).items():
        found = {}
        for day, amount in days.items():
            if day.startswith(f"{year}-"):
                found.setdefault(day[:7], []).append(amount)
        for month, amounts in found.items():
            yield place, month, sum(amounts), len(amounts)


def peaks(gauges, year):
    """(place, day, mm) of the hour with the most rain."""
    best = {}
    for gauge in gauges.values():
        for day, entry in sorted(gauge["days"].items()):
            if day.startswith(f"{year}-") and "peak" in entry:
                if gauge["place"] not in best or entry["peak"] > best[gauge["place"]][1]:
                    best[gauge["place"]] = day, entry["peak"]
    for place, (day, amount) in sorted(best.items()):
        yield place, day, amount
