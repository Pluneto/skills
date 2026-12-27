import os
import re
import tempfile

from . import sheet as sheets
from .errors import CueError, Problems
from .values import show_number, show_time


def write_change(name, sign, level):
    return name if name == sheets.OUT else f"{name} {sign}{level}"


def write_changes(changes):
    return ", ".join(write_change(*change) for change in changes)


def write_1(number, time, changes, note):
    line = f"{show_number(number)}  {show_time(time)}  {write_changes(changes)}"
    return [f"{line}  # {note}" if note else line]


def write_2(number, time, changes, note, fade=None, after=None):
    words = ["cue", show_number(number), *(("at", show_time(time)) if after is None else ("after", show_number(after)))]
    if fade is not None:
        words += ["fade", show_number(fade)]
    if note:
        words.append('"' + note.replace('"', "'") + '"')
    return [" ".join(words), *("  " + write_change(*change) for change in changes)]


def text_of(sheet, lines):
    text = "".join(line + sheet.ending for line in lines if line is not None)
    try:
        sheets.parse(sheet.path, text)
    except Problems as problems:
        raise CueError(f"refused: {problems.found[0][1]}")
    return text


def save(sheet, lines):
    replace(sheet.path, text_of(sheet, lines))


def replace(path, text):
    target = os.path.realpath(path)
    handle, temp = tempfile.mkstemp(dir=os.path.dirname(target), prefix=".cues-")
    with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
        out.write(text)
    os.chmod(temp, os.stat(target).st_mode & 0o777 if os.path.exists(target) else 0o644)
    os.replace(temp, target)


def set_time(sheet, lines, cue, time):
    old = lines[cue.line - 1]
    if sheet.version == 2:
        found = re.match(r"(cue\s+\S+\s+)(at|after)(\s+)(\S+)", old)
        lines[cue.line - 1] = f"{found[1]}at{found[3]}{show_time(time)}{old[found.end():]}"
    else:
        found = re.match(r"(\s*\S+\s+)(\S+)", old)
        lines[cue.line - 1] = found[1] + show_time(time) + old[found.end():]


def fix_time_after(sheet, lines, number):
    following = next((cue for cue in sheet.cues if cue.number > number), None)
    if following and following.after is not None:
        set_time(sheet, lines, following, following.time)


def add(sheet, number, time, changes, note, fade, after):
    if any(cue.number == number for cue in sheet.cues):
        raise CueError(f"cue {show_number(number)} is there already")
    if sheet.version == 1:
        if fade is not None or after is not None:
            raise CueError("version 1 knows no --fade and no --after")
        if any(sign for _, sign, _ in changes) or time != int(time):
            raise CueError("version 1 knows only whole seconds and levels without + or -")
    before = [cue for cue in sheet.cues if cue.number < number]
    later = [cue for cue in sheet.cues if cue.number > number]
    if before:
        place = max([before[-1].line, *before[-1].change_lines])
    else:
        place = later[0].line - 1 if later else len(sheet.lines)
    lines = list(sheet.lines)
    fix_time_after(sheet, lines, number)
    made = write_1(number, time, changes, note) if sheet.version == 1 else write_2(number, time, changes, note, fade, after)
    lines[place:place] = made
    save(sheet, lines)


def remove(sheet, number):
    cue = sheet.find(number)
    lines = list(sheet.lines)
    fix_time_after(sheet, lines, number)
    for line in (cue.line, *cue.change_lines):
        lines[line - 1] = None
    save(sheet, lines)


def retime(sheet, seconds, start):
    first = sheet.find(start).number if start is not None else 0
    lines = list(sheet.lines)
    for cue in sheet.cues:
        if cue.number >= first:
            if cue.time + seconds < 0:
                raise CueError(f"cue {show_number(cue.number)} would start before the show")
            if cue.after is None or cue.number == first:
                set_time(sheet, lines, cue, cue.time + seconds)
    save(sheet, lines)
