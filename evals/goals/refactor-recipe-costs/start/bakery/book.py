import json
from fractions import Fraction
from math import ceil
from pathlib import Path


class Mistake(Exception):
    pass


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def exact(number):
    return Fraction(str(number))


def recipe(book, name):
    if name not in book["recipes"]:
        raise Mistake(f"no recipe '{name}'")
    return book["recipes"][name]


def quarters_for(book, name, amount):
    return ceil(amount * 4 / exact(recipe(book, name)["makes"]))


def lines_of(book, name, quarters, way):
    if name in way:
        raise Mistake("loop: " + " > ".join([*way, name]))
    for item, amount in recipe(book, name)["uses"]:
        amount = exact(amount) * quarters / 4
        if amount == 0:
            continue
        if item not in book["recipes"] and item not in book["ingredients"]:
            raise Mistake(f"{name} uses unknown '{item}'")
        yield item, amount
