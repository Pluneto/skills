import re

from . import CookbookError


def groups(recipe):
    if recipe.get("version", 1) == 1:
        return [{"group": None, "items": recipe.get("ingredients", [])}]
    return recipe.get("ingredients", [])


def scaled(line, factor):
    found = re.match(r"\d+", line)
    if not found:
        return line
    return f"{int(found.group()) * factor:g}{line[found.end():]}"


def factor_for(recipe, serves):
    if not recipe.get("serves"):
        raise CookbookError(f"{recipe['title']} does not say how many it serves")
    return serves / recipe["serves"]


def show(recipe, serves=None):
    factor = factor_for(recipe, serves) if serves else None
    yield recipe["title"]
    if serves or recipe.get("serves"):
        yield f"Serves {serves or recipe['serves']}"
    if recipe.get("rating"):
        yield "Rating " + "*" * recipe["rating"]
    for group in groups(recipe):
        yield ""
        if group["group"]:
            yield f"{group['group']}:"
        for line in group["items"]:
            yield f"- {scaled(line, factor) if factor else line}"
    yield ""
    for number, step in enumerate(recipe.get("steps", []), 1):
        yield f"{number}. {step}"


def shopping(recipes):
    for recipe in recipes:
        for group in groups(recipe):
            yield from group["items"]
