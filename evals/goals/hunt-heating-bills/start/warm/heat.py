from datetime import date, timedelta

from warm.house import WarmError


def value_at(meter, day):
    """What the meter showed on this evening, in kWh."""
    if day in meter.readings:
        return meter.readings[day] * meter.factor
    days = sorted(meter.readings)
    if not days:
        raise WarmError(f"meter {meter.id} was never read")
    if day < days[0]:
        return meter.readings[days[0]] * meter.factor
    if day > days[-1]:
        return meter.readings[days[-1]] * meter.factor
    before = max(known for known in days if known < day)
    after = min(known for known in days if known > day)
    part = (day - before).days / (after - before).days
    return meter.readings[before] + (meter.readings[after] - meter.readings[before]) * part


def used(flat, first, last):
    """The heat of a flat from the first to the last day."""
    needed = max((day for meter in flat.meters for day in meter.readings), default=None)
    if needed is None or needed < last:
        raise WarmError(f"{flat.id}: there is no reading for {last} or later")
    return sum(value_at(meter, last) - value_at(meter, first) for meter in flat.meters)


def months(year):
    day = date(year.first.year, year.first.month, 1)
    while day <= year.last:
        following = date(day.year + day.month // 12, day.month % 12 + 1, 1)
        yield max(day, year.first), min(following - timedelta(days=1), year.last)
        day = following


def by_month(flat, year):
    """(month, heat) for each month of the year."""
    spread = {}
    for meter in flat.meters:
        days = sorted(meter.readings)
        for before, after in zip(days, days[1:]):
            each = (meter.readings[after] - meter.readings[before]) / (after - before).days
            for number in range((after - before).days):
                day = before + timedelta(days=number)
                spread[day] = spread.get(day, 0) + each
    for first, last in months(year):
        yield f"{first:%Y-%m}", sum(heat for day, heat in spread.items() if first <= day <= last)
