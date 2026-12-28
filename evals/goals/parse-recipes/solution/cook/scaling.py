import re
from dataclasses import replace

from cook.amounts import ONCE, measure, show
from cook.recipe import CookError, lines, load, read_text

PEOPLE = re.compile(r"((?:serves|for):\s*)(\d+)(.*)", re.DOTALL)


def factor(recipe, serves):
    if serves is None:
        return 1
    if not recipe.serves:
        raise CookError(f"{recipe.path}: doesn't say for how many people it is")
    return serves / recipe.serves


def times(amount, by):
    return replace(amount, low=amount.low * by, high=amount.high * by)


def scale_start(text, by):
    amount, length = measure(text)
    if amount is None and text.startswith("@"):
        return f"{show(times(ONCE, by))} {text}"
    if amount is None or amount.fixed:
        return text
    return show(times(amount, by)) + text[length:]


def scale_braces(match, by):
    text = match[1].strip()
    amount, length = measure(text)
    if amount is None or amount.fixed or length != len(text):
        return match[0]
    return match[0].replace(text, show(times(amount, by)))


def scaled(path, serves):
    recipe = load(path)
    by = factor(recipe, serves)
    text = read_text(path)
    if by == 1:
        return text
    done = []
    for kind, line in lines(text):
        if kind == "ingredient":
            start = len(line) - len(line[2:].lstrip())
            line = line[:start] + scale_start(line[start:], by)
        elif kind == "fact" and PEOPLE.fullmatch(line):
            line = PEOPLE.sub(lambda m: f"{m[1]}{serves}{m[3]}", line)
        elif kind == "method":
            line = re.sub(r"\{([^{}]*)\}", lambda m: scale_braces(m, by), line)
        done.append(line)
    return "".join(done)
