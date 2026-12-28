import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .errors import CueError, Problems
from .values import parse_change, parse_level, parse_name, parse_number, parse_seconds, parse_time

OUT = "out"
CUE = re.compile(r'cue\s+(\S+)\s+(at|after)\s+(\S+)(?:\s+fade\s+(\S+))?(?:\s+"([^"]*)")?\s*')


@dataclass
class Cue:
    line: int
    number: Decimal
    time: Decimal
    changes: list
    note: str = ""
    fade: Decimal = None
    after: Decimal = None
    change_lines: list = field(default_factory=list)


@dataclass
class Sheet:
    path: Path
    lines: list
    ending: str = "\n"
    title: str = ""
    cues: list = field(default_factory=list)
    version: int = 1
    header: bool = False
    groups: dict = field(default_factory=dict)
    group_lines: list = field(default_factory=list)

    def find(self, number):
        for cue in self.cues:
            if cue.number == number:
                return cue
        raise CueError(f"there is no cue {number}")


def split_note(line):
    found = re.search(r"\s#", line)
    if not found:
        return line.strip(), ""
    return line[:found.start()].strip(), line[found.end():].strip()


def add_change(changes, name, sign, level):
    if OUT in (name, *[known for known, _, _ in changes]) and changes:
        raise ValueError("out stands alone")
    if name in [known for known, _, _ in changes]:
        raise ValueError(f"{name} is named twice")
    changes.append((name, sign, level))


def parse_changes(text, version=2):
    changes = []
    for part in text.split(","):
        words = part.split()
        if words == [OUT]:
            add_change(changes, OUT, "", 0)
            continue
        if len(words) != 2:
            raise ValueError(f"not a change: {part.strip()}")
        if version == 1:
            level = "", parse_level(words[1].removesuffix("%"))
        else:
            level = parse_change(words[1])
        add_change(changes, parse_name(words[0]), *level)
    return changes


def parse_cue_1(sheet, line, number):
    body, note = split_note(line)
    words = body.split(None, 2)
    if len(words) < 3:
        raise ValueError("not a cue")
    time = parse_time(words[1])
    if time != int(time):
        raise ValueError(f"not a time: {words[1]}")
    return Cue(number, parse_number(words[0]), time, parse_changes(words[2], 1), note)


def parse_cue_2(sheet, line, number):
    found = CUE.fullmatch(line)
    if not found:
        raise ValueError("not a cue")
    cue = Cue(number, parse_number(found[1]), Decimal(0), [], (found[5] or "").strip())
    cue.fade = parse_seconds(found[4]) if found[4] else None
    if found[2] == "at":
        cue.time = parse_time(found[3])
    else:
        cue.after = parse_seconds(found[3])
        if not sheet.cues:
            raise ValueError("the first cue can't have after")
        cue.time = sheet.cues[-1].time + cue.after
    return cue


def parse_group(sheet, line, number):
    found = re.fullmatch(r"group\s+(\S+)\s*=\s*(.*)", line.strip())
    if not found:
        raise ValueError("not a group")
    if sheet.cues:
        raise ValueError("groups come before the first cue")
    name = parse_name(found[1])
    lights = [parse_name(part.strip()) for part in found[2].split(",")]
    if name in sheet.groups:
        raise ValueError(f"group {name} is there twice")
    if len(set(lights)) < len(lights):
        raise ValueError("a light is named twice")
    sheet.groups[name] = lights
    sheet.group_lines.append(number)
    return lights


def known_lights(path):
    file = path.parent / "lights.txt"
    return set(file.read_text(encoding="utf-8").split()) if file.exists() else None


def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise CueError(f"cannot read {path}: {error}")


def check_lights(names, lights):
    for name in names:
        if lights is not None and name != OUT and name not in lights:
            raise ValueError(f"we have no light {name}")


def parse(path, text):
    ending = "\r\n" if "\r\n" in text else "\n"
    sheet = Sheet(Path(path), text.splitlines(), ending)
    lights = known_lights(sheet.path)
    problems, current = [], None
    for number, line in enumerate(sheet.lines, 1):
        if number == 1 and line.startswith("CUES"):
            if line.strip() not in ("CUES 1", "CUES 2"):
                raise Problems([(1, f"version {line[4:].strip()} is not known")])
            sheet.version, sheet.header = int(line.strip()[-1]), True
            continue
        if not line.strip() or (line.strip() if sheet.version == 2 else line).startswith("#"):
            continue
        try:
            if line.startswith("title:"):
                if sheet.title or sheet.cues:
                    raise ValueError("the title comes once, before the first cue")
                sheet.title = line[6:].strip()
            elif sheet.version == 2 and line.startswith("group"):
                check_lights(parse_group(sheet, line, number), lights)
            elif sheet.version == 2 and line[0].isspace():
                if current is None:
                    raise ValueError("a change without a cue")
                current.change_lines.append(number)
                [(name, sign, level)] = parse_changes(line.replace(",", " , "))
                check_lights([name] if name not in sheet.groups else [], lights)
                add_change(current.changes, name, sign, level)
            else:
                current = None
                cue = (parse_cue_2 if sheet.version == 2 else parse_cue_1)(sheet, line, number)
                current = cue
                if sheet.cues and cue.number <= sheet.cues[-1].number:
                    raise ValueError(f"cue {cue.number} comes after cue {sheet.cues[-1].number}")
                if sheet.cues and cue.time < sheet.cues[-1].time:
                    raise ValueError("the time goes back")
                check_lights([name for name, _, _ in cue.changes], lights)
                sheet.cues.append(cue)
        except ValueError as error:
            problems.append((number, str(error)))
    problems += check_whole(sheet)
    if problems:
        raise Problems(problems)
    return sheet


def check_whole(sheet):
    for cue in sheet.cues:
        if sheet.version == 2 and not cue.change_lines:
            yield cue.line, "a cue without changes"
    used = {name for lights in sheet.groups.values() for name in lights}
    for name, line in zip(sheet.groups, sheet.group_lines):
        if name in used:
            yield line, f"{name} is a light and a group"


def load(path):
    return parse(path, read(path))
