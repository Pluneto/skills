import json
from fractions import Fraction
from math import ceil
from pathlib import Path


class Mistake(Exception):
    pass


class Loop(Mistake):
    pass


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def exact(number):
    return Fraction(str(number))


class Book:
    def __init__(self, data):
        self.ingredients, self.recipes = data["ingredients"], data["recipes"]
        self.sound, self.broken, self.lines = set(), {}, {}

    def recipe(self, name):
        if name not in self.recipes:
            raise Mistake(f"no recipe '{name}'")
        return self.recipes[name]

    def quarters_for(self, name, amount):
        return ceil(amount * 4 / exact(self.recipe(name)["makes"]))

    def made(self, name, quarters):
        return exact(self.recipe(name)["makes"]) * quarters / 4

    def uses(self, name):
        if name not in self.lines:
            self.lines[name] = [(item, exact(amount)) for item, amount in self.recipe(name)["uses"] if exact(amount)]
        return self.lines[name]

    def check(self, name):
        way = {name: None}
        try:
            self.follow(name, way)
        except Loop:
            raise
        except (Mistake, ValueError) as problem:
            self.broken.update(dict.fromkeys(way, str(problem)))
            raise

    def follow(self, name, way):
        waiting = [(name, iter(self.uses(name)))]
        while waiting:
            current, rest = waiting[-1]
            for item, _ in rest:
                if item in way:
                    raise Loop("loop: " + " > ".join([*way, item]))
                if item in self.broken:
                    raise Mistake(self.broken[item])
                if item in self.recipes and item not in self.sound:
                    way[item] = None
                    waiting.append((item, iter(self.uses(item))))
                    break
                if item not in self.recipes and item not in self.ingredients:
                    raise Mistake(f"{current} uses unknown '{item}'")
            else:
                self.sound.add(current)
                del way[current]
                waiting.pop()

    def needs(self, name, quarters):
        for item, amount in self.uses(name):
            amount = amount * quarters / 4
            yield item, amount, self.quarters_for(item, amount) if item in self.recipes else None

    def work_out(self, name, quarters, known, combine):
        self.check(name)
        waiting = [(name, quarters)]
        while waiting:
            job = waiting[-1]
            if job not in known:
                needs = list(self.needs(*job))
                missing = [(item, made) for item, _, made in needs if made and (item, made) not in known]
                if missing:
                    waiting += missing
                    continue
                known[job] = combine(job, needs)
            waiting.pop()
        return known[name, quarters]
