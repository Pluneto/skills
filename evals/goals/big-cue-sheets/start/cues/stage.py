from .sheet import OUT


def after(cues):
    levels = {}
    for cue in cues:
        for name, level in cue.changes:
            if name == OUT:
                levels.clear()
            else:
                levels[name] = level
    return {name: level for name, level in levels.items() if level}
