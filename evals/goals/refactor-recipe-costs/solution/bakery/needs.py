from collections import Counter
from math import ceil

from .book import exact


class Needs:
    def __init__(self, book):
        self.book, self.known = book, {}

    def combine(self, job, needs):
        total = Counter()
        for item, amount, quarters in needs:
            if quarters:
                total.update(self.known[item, quarters])
            else:
                total[item] += amount
        return total

    def ingredients(self, name, quarters):
        return self.book.work_out(name, quarters, self.known, self.combine)


def packs_for(book, wanted):
    needs, total = Needs(book), Counter()
    for name, quarters in wanted:
        total.update(needs.ingredients(name, quarters))
    return {item: ceil(amount / exact(book.ingredients[item]["pack"])) for item, amount in sorted(total.items())}


def label(book, name):
    known = book.ingredients
    weights = {item: amount * exact(known[item].get("weight", 1)) for item, amount in Needs(book).ingredients(name, 4).items()}
    least = sum(weights.values()) * 2 / 100
    order = sorted(weights, key=lambda item: (weights[item] < least, 0 if weights[item] < least else -weights[item], item))
    return order, sorted({allergen for item in weights for allergen in known[item].get("allergens", [])})
