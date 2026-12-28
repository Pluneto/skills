import os
import tempfile

from . import sheet as sheets
from .errors import CueError, Problems
from .values import show_number, show_time


def write_changes(changes):
    return ", ".join(name if name == sheets.OUT else f"{name} {level}" for name, level in changes)


def write_cue(number, time, changes, note):
    line = f"{show_number(number)}  {show_time(time)}  {write_changes(changes)}"
    return f"{line}  # {note}" if note else line


def save(sheet, lines):
    text = "".join(line + sheet.ending for line in lines)
    try:
        sheets.parse(sheet.path, text)
    except Problems as problems:
        raise CueError(f"refused: {problems.found[0][1]}")
    replace(sheet.path, text)


def replace(path, text):
    target = os.path.realpath(path)
    handle, temp = tempfile.mkstemp(dir=os.path.dirname(target), prefix=".cues-")
    with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
        out.write(text)
    os.chmod(temp, os.stat(target).st_mode & 0o777 if os.path.exists(target) else 0o644)
    os.replace(temp, target)


def add(sheet, number, time, changes, note):
    if any(cue.number == number for cue in sheet.cues):
        raise CueError(f"cue {show_number(number)} is there already")
    before = [cue for cue in sheet.cues if cue.number < number]
    later = [cue for cue in sheet.cues if cue.number > number]
    place = before[-1].line if before else later[0].line - 1 if later else len(sheet.lines)
    lines = list(sheet.lines)
    lines.insert(place, write_cue(number, time, changes, note))
    save(sheet, lines)


def remove(sheet, number):
    cue = sheet.find(number)
    save(sheet, [line for place, line in enumerate(sheet.lines, 1) if place != cue.line])


def retime(sheet, seconds, start):
    first = sheet.find(start).number if start is not None else 0
    lines = list(sheet.lines)
    for cue in sheet.cues:
        if cue.number >= first:
            if cue.time + seconds < 0:
                raise CueError(f"cue {show_number(cue.number)} would start before the show")
            old = lines[cue.line - 1]
            words = old.split(None, 2)
            place = old.index(words[1], old.index(words[0]) + len(words[0]))
            lines[cue.line - 1] = old[:place] + show_time(cue.time + seconds) + old[place + len(words[1]):]
    save(sheet, lines)
