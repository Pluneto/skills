from .days import today
from .files import years
from .money import show
from .numbers import of_kinds, of_purposes, of_year


def cell(name, value):
    if value is None:
        return "-"
    if name == "costs":
        return show(value)
    return f"{value:.1f}" if name == "stay" else str(value)


def year(folder, wanted):
    now, before = of_year(folder, wanted), of_year(folder, wanted - 1)
    return [f"{name}  {cell(name, now[name])}  {cell(name, before[name])}" for name in now]


def all_years(folder):
    lines = []
    for number in range(min(years(folder), default=today().year), today().year + 1):
        found = of_year(folder, number)
        lines.append(f"{number}  arrived {found['arrived']}  adopted {found['adopted']}  nights {found['nights']}  costs {show(found['costs'])}")
    return lines


def purposes(folder, wanted):
    return [f"{what}  {show(amount)}" for what, amount in sorted(of_purposes(folder, wanted).items())]


def kinds(folder, wanted):
    found, general = of_kinds(folder, wanted)
    lines = [f"{kind}  arrived {row['arrived']}  nights {row['nights']}  costs {show(row['costs'])}" for kind, row in sorted(found.items())]
    return [*lines, f"general  {show(general)}"]
