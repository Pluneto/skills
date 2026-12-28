from .sheet import OUT


def resolved(cue, groups, before):
    if cue.changes and cue.changes[0][0] == OUT:
        return {name: 0 for name in before}
    named = {name for name, _, _ in cue.changes}
    levels = {}
    for name, sign, level in cue.changes:
        for light in groups.get(name, [name]):
            if light != name and light in named:
                levels.setdefault(light, None)
                continue
            change = {"+": level, "-": -level}.get(sign)
            levels[light] = level if change is None else min(100, max(0, before.get(light, 0) + change))
    return levels


def each(sheet):
    levels = {}
    for cue in sheet.cues:
        changed = resolved(cue, sheet.groups, levels)
        levels = {name: level for name, level in {**levels, **changed}.items() if level}
        yield cue, changed, levels
