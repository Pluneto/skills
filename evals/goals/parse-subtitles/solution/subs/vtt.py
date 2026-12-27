import re

from subs.model import Cue, Document, SubsError, in_order, read_time, show_time
from subs.srt import blocks

HEADER = re.compile(r"WEBVTT([ \t].*)?")
STAMP = re.compile(r"<((?:\d+:)?\d\d:\d\d\.\d{3})>")
CHARACTERS = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&nbsp;": "\u00a0"}


def is_vtt(text):
    return bool(HEADER.fullmatch(text.partition("\n")[0]))


def starts(line, *words):
    return line.split(maxsplit=1)[0] in words and line.startswith(words)


def parse(text):
    header, _, body = text.partition("\n")
    lines = body.split("\n")
    size = next((n for n, line in enumerate(lines) if not line.strip()), len(lines))
    header = "\n".join([header.rstrip(), *(line.rstrip() for line in lines[:size])])
    cues, opening, notes = [], [], []
    for block in blocks("\n" * (size + 1) + "\n".join(lines[size:])):
        whole = "\n".join(line for _, line in block)
        timed = "-->" in block[0][1] or len(block) > 1 and "-->" in block[1][1]
        if not timed and starts(block[0][1], "NOTE"):
            notes.append(whole)
        elif not timed and not cues and starts(block[0][1], "STYLE", "REGION"):
            opening += [*notes, whole]
            notes = []
        else:
            cues.append(read_cue(block, tuple(notes)))
            notes = []
    return Document("vtt", cues, header, tuple(opening), tuple(notes))


def read_cue(block, notes):
    name = ""
    if "-->" not in block[0][1] and len(block) > 1:
        name, block = block[0][1], block[1:]
    number, line = block[0]
    start, arrow, rest = line.partition("-->")
    end, *settings = rest.split(maxsplit=1) or [""]
    start, end = read_time(start.strip()), read_time(end)
    if not arrow or start is None or end is None:
        raise SubsError(f"{number}: expected a time line such as 00:00:01.000 --> 00:00:02.000")
    return Cue(start, end, "\n".join(text for _, text in block[1:]), number, name, "".join(settings), notes)


def write(document):
    parts = [document.header or "WEBVTT", *document.opening]
    for cue in in_order(document.cues):
        times = f"{show_time(cue.start, '.')} --> {show_time(cue.end, '.')}"
        parts += [*cue.notes, "\n".join([*filter(None, [cue.name]), " ".join(filter(None, [times, cue.settings])),
                                         *filter(None, [cue.text])])]
    return "\n\n".join([*parts, *document.closing]) + "\n"


def move_stamps(text, ms):
    return STAMP.sub(lambda m: f"<{show_time(max(0, read_time(m[1]) + ms), '.')}>", text)


def plain_tag(match):
    tag = re.fullmatch(r"<(/?)([biu])(?:[.\s][^>]*)?>", match[0])
    return f"<{tag[1]}{tag[2]}>" if tag else ""


def to_srt(text):
    text = re.sub(r"<[^>]*>", plain_tag, text)
    return re.sub("|".join(CHARACTERS), lambda m: CHARACTERS[m[0]], text)


def from_srt(text):
    parts = re.split(r"(</?[A-Za-z][^>]*>)", text)
    for place, part in enumerate(parts):
        if place % 2:
            tag = re.fullmatch(r"<(/?)([biuBIU])\s*>", part)
            parts[place] = f"<{tag[1]}{tag[2].lower()}>" if tag else ""
        else:
            parts[place] = part.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "".join(parts)
