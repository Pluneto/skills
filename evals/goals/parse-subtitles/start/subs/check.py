from subs.model import in_order


def problems(cues):
    found = []
    for cue in cues:
        if cue.end <= cue.start:
            found.append((cue.line, "ends before it starts"))
        if not cue.text.strip():
            found.append((cue.line, "has no text"))
    ordered = in_order(cues)
    for before, cue in zip(ordered, ordered[1:]):
        if cue.start < before.end:
            found.append((cue.line, f"starts before the one on line {before.line} ends"))
    return sorted(found)
