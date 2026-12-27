from fractions import Fraction
from math import ceil, floor

from .book import exact


class Costs:
    def __init__(self, book, prices=None):
        self.book, self.prices = book, prices or {}
        self.known = {}

    def ingredient_cents(self, name, amount):
        ingredient = self.book.ingredients[name]
        price = self.prices.get(name, ingredient["price"])
        return ceil(amount * exact(price) * 100 / exact(ingredient["pack"]))

    def lines(self, needs):
        for item, amount, quarters in needs:
            if quarters:
                yield item, self.book.made(item, quarters), self.known[item, quarters][1]
            else:
                yield item, amount, self.ingredient_cents(item, amount)

    def combine(self, job, needs):
        total = sum(cents for _, _, cents in self.lines(needs))
        loss = floor(total * exact(self.book.recipe(job[0]).get("loss", 0)) / 100 + Fraction(1, 2))
        return loss, total + loss

    def loss_and_total(self, name, quarters):
        return self.book.work_out(name, quarters, self.known, self.combine)
