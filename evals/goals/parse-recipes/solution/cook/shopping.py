import unicodedata
from fractions import Fraction
from math import ceil
from pathlib import Path

from cook.amounts import LARGE, ONCE, show, small
from cook.recipe import CookError, load
from cook.scaling import factor, times


def needs(recipe, by, open_files):
    here = Path(recipe.path).resolve()
    if here in open_files:
        raise CookError(f"{recipe.path}: needs itself")
    for item in recipe.ingredients:
        amount = item.amount
        if item.name.startswith("@"):
            amount = amount or ONCE
            other = load(Path(recipe.path).parent / item.name[1:].strip())
            yield from needs(other, amount.high * (1 if amount.fixed else by), {*open_files, here})
        else:
            yield item.name, amount if amount is None or amount.fixed else times(amount, by)


def round_up(value, unit):
    whole = ceil(value)
    return Fraction(ceil(value / 10) * 10) if unit in LARGE and whole >= 1000 else Fraction(whole)


def plain(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)), name


def shopping_list(orders):
    totals, names = {}, {}
    for path, serves in orders:
        recipe = load(path)
        for name, amount in needs(recipe, factor(recipe, serves), set()):
            key = " ".join(name.casefold().split())
            names.setdefault(key, name)
            amount = small(amount) if amount else None
            place = (key, amount.unit if amount else None)
            totals[place] = totals.get(place, 0) + (amount.high if amount else 0)
    lines = []
    for (key, unit), total in sorted(totals.items(), key=lambda pair: (plain(pair[0][0]), pair[0][1] is None, pair[0][1] or "")):
        if unit is None:
            lines.append(f"- {names[key]}")
        else:
            total = round_up(total, unit)
            lines.append(f"- {show(ONCE.of(total, unit))} {names[key]}")
    return lines
