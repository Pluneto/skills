from .days import of_year, today
from .money import show
from .numbers import count, of_kinds, of_purposes


def cell(name, value):
    if value is None:
        return "-"
    if name == "costs":
        return show(value)
    return f"{value:.1f}" if name == "stay" else str(value)


def year(records, wanted):
    now, before = count(records, wanted), count(records, wanted - 1)
    return [f"{name}  {cell(name, now[name])}  {cell(name, before[name])}" for name in now]


def all_years(records):
    lines = []
    for number in range(records.first_year or today().year, today().year + 1):
        found = count(records, number)
        lines.append(f"{number}  arrived {found['arrived']}  adopted {found['adopted']}  nights {found['nights']}  costs {show(found['costs'])}")
    return lines


def purposes(records, wanted):
    return [f"{what}  {show(amount)}" for what, amount in sorted(of_purposes(records, wanted).items())]


def kinds(records, wanted):
    found, general = of_kinds(records, of_year(wanted))
    lines = [f"{kind}  arrived {row['arrived']}  nights {row['nights']}  costs {show(row['costs'])}" for kind, row in sorted(found.items())]
    return [*lines, f"general  {show(general)}"]

