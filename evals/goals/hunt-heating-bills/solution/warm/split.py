from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction

from warm.heat import used, whole

OWNER = "(owner)"
BY_AREA = Fraction(3, 10)


@dataclass
class Bill:
    flat: str
    name: str
    days: int
    kwh: int
    total: Decimal


def in_year(flat, year):
    """The tenancies of a flat that touch the year, cut to the year."""
    return [replace(tenancy, first=max(tenancy.first, year.first), last=min(tenancy.last or year.last, year.last))
            for tenancy in flat.tenancies if tenancy.first <= year.last and (tenancy.last is None or tenancy.last >= year.first)]


def length(first, last):
    return (last - first).days + 1


def in_cents(costs, parts):
    exact = [costs * 100 * part for part in parts]
    cents = [int(amount) for amount in exact]
    missing = int(costs * 100) - sum(cents)
    for number in sorted(range(len(parts)), key=lambda number: cents[number] - exact[number])[:missing]:
        cents[number] += 1
    return [Decimal(amount).scaleb(-2).quantize(Decimal("0.01")) for amount in cents]


def bills(house, name):
    year = house.year(name)
    days = length(year.first, year.last)
    heat = {flat.id: used(flat, year.first, year.last) for flat in house.flats}
    area, everything = sum(flat.area for flat in house.flats), sum(heat.values())
    by_area = BY_AREA if everything else Fraction(1)
    rows = []
    for flat in house.flats:
        empty, rest = days, heat[flat.id]
        for tenancy in in_year(flat, year):
            rented, kwh = length(tenancy.first, tenancy.last), used(flat, tenancy.first, tenancy.last)
            rows.append((flat, tenancy.name, rented, kwh))
            empty, rest = empty - rented, rest - kwh
        if empty:
            rows.append((flat, OWNER, empty, rest))
    parts = [by_area * flat.area / area * Fraction(rented, days) + (1 - by_area) * kwh / (everything or 1) for flat, _, rented, kwh in rows]
    return [Bill(flat.id, who, rented, int(whole(kwh)), total) for (flat, who, rented, kwh), total in zip(rows, in_cents(year.costs, parts))]


def by_flat(house, name):
    totals = {flat.id: Decimal(0) for flat in house.flats}
    for bill in bills(house, name):
        totals[bill.flat] += bill.total
    return totals
