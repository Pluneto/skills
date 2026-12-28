from datetime import date, timedelta
from fractions import Fraction

from warm.house import WarmError

DAY = timedelta(days=1)


def value_at(meter, day):
    """What the meter showed on this evening, in kWh."""
    days = sorted(meter.readings)
    if not days:
        raise WarmError(f"meter {meter.id} was never read")
    day = min(max(day, days[0]), days[-1])
    before = max(known for known in days if known <= day)
    after = min(known for known in days if known >= day)
    value = meter.readings[before]
    if before != after:
        value += (meter.readings[after] - value) * Fraction((day - before).days, (after - before).days)
    return value * meter.factor


def used(flat, first, last):
    """The heat of a flat from the first to the last day, both included."""
    needed = max((day for meter in flat.meters for day in meter.readings), default=None)
    if needed is None or needed < last:
        raise WarmError(f"{flat.id}: there is no reading for {last} or later")
    return sum(value_at(meter, last) - value_at(meter, first - DAY) for meter in flat.meters)


def whole(heat):
    return (2 * heat + 1) // 2


def months(year):
    day = date(year.first.year, year.first.month, 1)
    while day <= year.last:
        following = date(day.year + day.month // 12, day.month % 12 + 1, 1)
        yield max(day, year.first), min(following - DAY, year.last)
        day = following


def by_month(flat, year):
    """(month, heat) for each month of the year."""
    for first, last in months(year):
        yield f"{first:%Y-%m}", sum(value_at(meter, last) - value_at(meter, first - DAY) for meter in flat.meters)
