from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from .days import nights, today
from .money import show
from .numbers import is_in, is_in_house

HEAD = "kind;animals;nights;costs;per night;still here"


def written(day):
    return f"{day:%d.%m.%Y}"


def comma(text):
    return str(text).replace(".", ",")


def line(name, counted, bills, period):
    count = sum(nights(animal.arrived, animal.left, period) for animal in counted)
    costs = sum(bill.amount for bill in bills)
    per_night = (Decimal(costs) / count).quantize(Decimal("0.001"), ROUND_HALF_UP) if count else "-"
    still_here = "yes" if any(is_in_house(animal, today()) for animal in counted) else "no"
    return count, ";".join([name.upper(), str(len(counted)), str(count), comma(show(costs)), comma(per_night), still_here])


def in_period(records, period):
    return [animal for animal in records.animals if nights(animal.arrived, animal.left, period)]


def report(records, period):
    counted = in_period(records, period)
    bills = [bill for bill in records.bills if bill.animal and is_in(bill.day, period)]
    kinds = sorted({animal.kind for animal in counted} | {bill.animal.kind for bill in bills})
    lines = [line(kind, [animal for animal in counted if animal.kind == kind], [bill for bill in bills if bill.animal.kind == kind], period) for kind in kinds]
    lines.sort(key=lambda pair: -pair[0])
    return [f"period;{written(period[0])}-{written(period[1])}", HEAD, *(text for _, text in lines), line("total", counted, bills, period)[1],
            f"left out;{len(records.problems)}"]


def animals(records, period):
    lines = []
    for animal in in_period(records, period):
        count, first = nights(animal.arrived, animal.left, period), max(animal.arrived, period[0])
        last = first + timedelta(days=count - 1)
        lines.append((first, animal.full, ";".join([f"{animal.year}-{animal.number}", animal.name, written(first), written(last), str(count)])))
    return [text for *_, text in sorted(lines)]
