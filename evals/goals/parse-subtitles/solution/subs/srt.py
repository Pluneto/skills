from subs.model import Cue, SubsError, in_order, read_time, show_time


def blocks(text):
    block = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.strip():
            block.append((number, line.rstrip()))
        elif block:
            yield block
            block = []
    if block:
        yield block


def parse(text):
    cues = []
    for block in blocks(text):
        if len(block) > 1 and block[0][1].strip().isdecimal() and "-->" in block[1][1]:
            block = block[1:]
        number, line = block[0]
        start, arrow, end = line.partition("-->")
        start, end = start.strip(), end.strip()
        start, end = (read_time(time) if time.count(":") == 2 else None for time in (start, end))
        if not arrow or start is None or end is None:
            raise SubsError(f"{number}: expected a time line such as 00:00:01,000 --> 00:00:02,000")
        cues.append(Cue(start, end, "\n".join(text for _, text in block[1:]), number))
    return cues


def write(cues):
    return "\n".join(f"{number}\n{show_time(cue.start)} --> {show_time(cue.end)}\n{cue.text}\n"
                     for number, cue in enumerate(in_order(cues), 1))
