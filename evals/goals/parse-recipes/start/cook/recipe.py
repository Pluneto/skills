import re
from dataclasses import dataclass, field
from pathlib import Path

from cook.amounts import Amount, read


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


def load(path):
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise CookError(f"{path}: {getattr(error, 'strerror', None) or 'is not UTF-8'}") from None
    return parse(text, str(path))


def parse(text, path=""):
    recipe = Recipe(path)
    for number, line in enumerate(text.splitlines(), 1):
        fact = re.fullmatch(r"([a-z]+):\s*(.*?)\s*", line)
        if line.startswith("#"):
            continue
        if line.startswith("- "):
            amount, rest = read(line[2:].strip())
            name, _, note = rest.partition(",")
            if not name.strip():
                recipe.problems.append((number, "an ingredient needs a name"))
            recipe.ingredients.append(Ingredient(amount, name.strip(), note.strip(), number))
        elif fact and not recipe.ingredients and not any(recipe.method):
            recipe.facts[fact[1]] = fact[2]
        else:
            recipe.method.append(line.rstrip())
    return recipe
