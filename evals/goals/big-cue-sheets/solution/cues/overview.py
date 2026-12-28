from . import stage
from .values import show_number


def lights(sheet):
    highest, uses = {}, {}
    for cue, changed, levels in stage.each(sheet):
        for name in changed if cue.changes[0][0] != "out" else ():
            uses[name] = uses.get(name, 0) + 1
        for name, level in levels.items():
            highest[name] = max(level, highest.get(name, 0))
    for name in sorted(uses):
        yield f"{name}  {uses[name]} {'cue' if uses[name] == 1 else 'cues'}  at most {highest.get(name, 0)}"


def picture(sheet):
    return {cue.number: (cue.time, levels) for cue, _, levels in stage.each(sheet)}


def compare(one, other):
    first, second = picture(one), picture(other)
    for number in sorted({*first, *second}):
        if number not in second:
            yield f"only in {one.path}: {show_number(number)}"
        elif number not in first:
            yield f"only in {other.path}: {show_number(number)}"
        elif first[number][0] != second[number][0]:
            yield f"other time: {show_number(number)}"
        elif first[number][1] != second[number][1]:
            yield f"other lights: {show_number(number)}"
