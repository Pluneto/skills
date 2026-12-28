from . import stage
from .values import show_number


def lights(sheet):
    highest, uses = {}, {}
    for place, cue in enumerate(sheet.cues):
        for name, _ in cue.changes:
            if name != "out":
                uses[name] = uses.get(name, 0) + 1
        for name, level in stage.after(sheet.cues[:place + 1]).items():
            highest[name] = max(level, highest.get(name, 0))
    for name in sorted(uses):
        yield f"{name}  {uses[name]} {'cue' if uses[name] == 1 else 'cues'}  at most {highest.get(name, 0)}"


def picture(sheet):
    return {cue.number: (cue.time, stage.after(sheet.cues[:place + 1])) for place, cue in enumerate(sheet.cues)}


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
