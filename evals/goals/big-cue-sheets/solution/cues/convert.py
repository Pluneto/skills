import os
from pathlib import Path

from . import edit, stage
from .errors import CueError, Problems

DESK_FADE = 2


def losses(sheet):
    for cue in sheet.cues:
        if cue.fade not in (None, DESK_FADE):
            yield cue.line, "fade is lost"
        if cue.time != int(cue.time):
            yield cue.line, "part of a second is lost"


def cue_lines(sheet, version):
    for cue, changed, _ in stage.each(sheet):
        if version == 2:
            yield cue, edit.write_2(cue.number, cue.time, cue.changes, cue.note)
        else:
            changes = cue.changes if cue.changes[0][0] == "out" else [(name, "", level) for name, level in changed.items()]
            yield cue, edit.write_1(cue.number, int(cue.time), changes, cue.note)


def lines_for(sheet, version):
    lines = [line.lstrip() if line.lstrip().startswith("#") else line for line in sheet.lines]
    for number in sheet.group_lines:
        lines[number - 1] = None
    for cue, made in cue_lines(sheet, version):
        for number in cue.change_lines:
            lines[number - 1] = None
        lines[cue.line - 1] = "\n".join(made)
    if sheet.header:
        lines = lines[1:]
    return "\n".join([f"CUES {version}", *(line for line in lines if line is not None)]).split("\n")


def convert(sheet, version, out, lossy):
    if sheet.version == version:
        return f"already version {version}"
    lost = [] if version == 2 or lossy else list(losses(sheet))
    if lost:
        raise Problems(lost)
    target = Path(out) if out else Path(f"{sheet.path}.v{sheet.version}")
    if os.path.lexists(target):
        raise CueError(f"{target} exists already")
    text = edit.text_of(sheet, lines_for(sheet, version))
    if out:
        edit.replace(target, text)
    else:
        edit.replace(target, sheet.path.read_bytes().decode("utf-8"))
        os.chmod(target, sheet.path.stat().st_mode & 0o777)
        edit.replace(sheet.path, text)
    return None
