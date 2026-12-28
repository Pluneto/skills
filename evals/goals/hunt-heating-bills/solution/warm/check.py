from datetime import date

MOST_PER_DAY = 200


def problems(house):
    for flat in house.flats:
        for meter in flat.meters:
            days = sorted(meter.readings)
            for before, after in zip(days, days[1:]):
                heat = (meter.readings[after] - meter.readings[before]) * meter.factor
                if heat < 0:
                    yield f"{flat.id}: meter {meter.id} goes backwards on {after}"
                elif heat / (after - before).days > MOST_PER_DAY:
                    yield f"{flat.id}: meter {meter.id} can't have used that much until {after}"
        for one, other in zip(flat.tenancies, flat.tenancies[1:]):
            if other.first <= (one.last or date.max):
                yield f"{flat.id}: {one.name} and {other.name} are there on the same day"
