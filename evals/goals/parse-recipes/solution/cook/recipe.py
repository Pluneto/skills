import re
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from cook.amounts import Amount, read

FACT = re.compile(r"([a-z]+):\s*(.*?)\s*")


class CookError(Exception):
    pass


@dataclass(frozen=True)
class Ingredient:
    amount: Amount | None
    name: str
    note: str
    line: int


@dataclass
class Recipe:
    path: str
    facts: dict = field(default_factory=dict)
    ingredients: list = field(default_factory=list)
    method: list = field(default_factory=list)
    problems: list = field(default_factory=list)

    @property
    def serves(self):
        match = re.match(r"\d+", self.facts.get("serves") or self.facts.get("for") or "")
        return Fraction(match[0]) if match else None


def read_text(path):
    try:
        return Path(path).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise CookError(f"{path}: {getattr(error, 'strerror', None) or 'is not UTF-8'}") from None


def load(path):
    return parse(read_text(path), str(path))


def lines(text):
    facts = True
    if text.startswith("\ufeff"):
        yield "mark", text[0]
        text = text[1:]
    for line in text.splitlines(keepends=True):
        if line.startswith("#"):
            yield "comment", line
        elif line.startswith("- "):
            facts = False
            yield "ingredient", line
        elif facts and FACT.fullmatch(line):
            yield "fact", line
        else:
            facts = facts and not line.strip()
            yield "method", line


def parse(text, path=""):
    recipe = Recipe(path)
    for number, (kind, line) in enumerate((pair for pair in lines(text) if pair[0] != "mark"), 1):
        if kind == "ingredient":
            amount, rest = read(line[2:].strip())
            name, _, note = rest.partition(",")
            if not name.strip():
                recipe.problems.append((number, "an ingredient needs a name"))
            recipe.ingredients.append(Ingredient(amount, name.strip(), note.strip(), number))
        elif kind == "fact":
            fact = FACT.fullmatch(line)
            recipe.facts[fact[1]] = fact[2]
        elif kind == "method":
            recipe.method.append(line.rstrip())
    return recipe
