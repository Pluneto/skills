from collections import Counter
from math import ceil

from .book import exact, lines_of, quarters_for


def ingredients_for(book, name, quarters, way=()):
    total = Counter()
    for item, amount in lines_of(book, name, quarters, way):
        if item in book["recipes"]:
            total.update(ingredients_for(book, item, quarters_for(book, item, amount), (*way, name)))
        else:
            total[item] += amount
    return total


def packs_for(book, wanted):
    total = Counter()
    for name, quarters in wanted:
        total.update(ingredients_for(book, name, quarters))
    return {item: ceil(amount / exact(book["ingredients"][item]["pack"])) for item, amount in sorted(total.items())}


def label(book, name):
    known = book["ingredients"]
    weights = {item: amount * exact(known[item].get("weight", 1)) for item, amount in ingredients_for(book, name, 4).items()}
    least = sum(weights.values()) * 2 / 100
    order = sorted(weights, key=lambda item: (weights[item] < least, 0 if weights[item] < least else -weights[item], item))
    return order, sorted({allergen for item in weights for allergen in known[item].get("allergens", [])})
