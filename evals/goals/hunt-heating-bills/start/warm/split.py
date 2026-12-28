from dataclasses import dataclass
from decimal import Decimal

from warm.heat import used

OWNER = "(owner)"
BY_AREA = 0.3


@dataclass
class Bill:
    flat: str
    name: str
    days: int
    kwh: int
    total: Decimal


def in_year(flat, year):
    """The tenancies of a flat that touch the year, cut to the year."""
    found = []
    for tenancy in flat.tenancies:
        if tenancy.first <= year.last and (tenancy.last is None or tenancy.last >= year.first):
            tenancy.first = max(tenancy.first, year.first)
            tenancy.last = min(tenancy.last or year.last, year.last)
            found.append(tenancy)
    return found


def bills(house, name):
    year = house.year(name)
    days = (year.last - year.first).days
    heat = {flat.id: used(flat, year.first, year.last) for flat in house.flats}
    per_metre = round(year.costs * BY_AREA / sum(flat.area for flat in house.flats), 2)
    per_kwh = round(year.costs * (1 - BY_AREA) / sum(heat.values()), 4)

    def bill(flat, who, rented, kwh):
        total = per_metre * flat.area * rented / days + per_kwh * kwh
        return Bill(flat.id, who, rented, round(kwh), Decimal(f"{total:.2f}"))
    found = []
    for flat in house.flats:
        empty, rest = days, heat[flat.id]
        for tenancy in in_year(flat, year):
            rented = (tenancy.last - tenancy.first).days
            kwh = used(flat, tenancy.first, tenancy.last)
            found.append(bill(flat, tenancy.name, rented, kwh))
            empty, rest = empty - rented, rest - kwh
        if empty > 0:
            found.append(bill(flat, OWNER, empty, rest))
    return found


def by_flat(house, name):
    totals = {flat.id: Decimal(0) for flat in house.flats}
    for bill in bills(house, name):
        totals[bill.flat] += bill.total
    return totals
