from fractions import Fraction

from . import CookbookError, ingredients


def groups(recipe):
    version = recipe.get("version", 1)
    written = recipe.get("ingredients", [])
    if version == 1:
        written = [{"group": None, "items": written}]
    if version < 3:
        try:
            return [{**group, "items": [ingredients.parse(line) for line in group["items"]]} for group in written]
        except (ValueError, TypeError, KeyError) as error:
            raise CookbookError(f"{recipe['title']} has ingredients that can't be read: {error}")
    return written


def upgraded(recipe):
    return {**recipe, "version": 3, "ingredients": groups(recipe)}


def factor_for(recipe, serves):
    if not recipe.get("serves"):
        raise CookbookError(f"{recipe['title']} does not say how many it serves")
    return Fraction(serves) / Fraction(recipe["serves"])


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
        for item in group["items"]:
            yield f"- {ingredients.line(item, factor) if factor else item['text']}"
    yield ""
    for number, step in enumerate(recipe.get("steps", []), 1):
        yield f"{number}. {step}"


def shopping(recipes):
    items = [item for recipe in recipes for group in groups(recipe) for item in group["items"]]
    return [ingredients.line(item) for item in ingredients.total(items)]
