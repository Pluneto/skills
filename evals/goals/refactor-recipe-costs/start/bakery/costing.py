from fractions import Fraction
from math import ceil, floor

from .book import exact, lines_of, quarters_for, recipe


def ingredient_cents(book, name, amount):
    ingredient = book["ingredients"][name]
    return ceil(amount * exact(ingredient["price"]) * 100 / exact(ingredient["pack"]))


def loss_cents(book, name, cents):
    return floor(cents * exact(recipe(book, name).get("loss", 0)) / 100 + Fraction(1, 2))


def recipe_cents(book, name, quarters, way=()):
    lines = [cents for _, _, cents in cost_lines(book, name, quarters, way)]
    return sum(lines) + loss_cents(book, name, sum(lines))


def cost_lines(book, name, quarters, way=()):
    found = []
    for item, amount in lines_of(book, name, quarters, way):
        if item in book["recipes"]:
            needed = quarters_for(book, item, amount)
            cents = recipe_cents(book, item, needed, (*way, name))
            found.append((item, exact(recipe(book, item)["makes"]) * needed / 4, cents))
        else:
            found.append((item, amount, ingredient_cents(book, item, amount)))
    return found
