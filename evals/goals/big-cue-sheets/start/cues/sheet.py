import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .errors import CueError, Problems
from .values import parse_level, parse_name, parse_number, parse_time

OUT = "out"


@dataclass
class Cue:
    line: int
    number: Decimal
    time: int
    changes: list
    note: str = ""


@dataclass
class Sheet:
    path: Path
    lines: list
    ending: str = "\n"
    title: str = ""
    cues: list = field(default_factory=list)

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


def parse_changes(text):
    if text == OUT:
        return [(OUT, 0)]
    changes = []
    for part in text.split(","):
        words = part.split()
        if len(words) != 2:
            raise ValueError(f"not a change: {part.strip()}")
        name = parse_name(words[0])
        if name in [known for known, _ in changes]:
            raise ValueError(f"{name} is named twice")
        changes.append((name, parse_level(words[1].removesuffix("%"))))
    return changes


def parse_cue(line, number):
    body, note = split_note(line)
    words = body.split(None, 2)
    if len(words) < 3:
        raise ValueError("not a cue")
    return Cue(number, parse_number(words[0]), parse_time(words[1]), parse_changes(words[2]), note)


def known_lights(path):
    file = path.parent / "lights.txt"
    return set(file.read_text(encoding="utf-8").split()) if file.exists() else None


def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise CueError(f"cannot read {path}: {error}")


def parse(path, text):
    ending = "\r\n" if "\r\n" in text else "\n"
    sheet = Sheet(Path(path), text.splitlines(), ending)
    lights = known_lights(sheet.path)
    problems = []
    for number, line in enumerate(sheet.lines, 1):
        if not line.strip() or line.startswith("#"):
            continue
        if number == 1 and line.startswith("CUES"):
            if line.strip() != "CUES 1":
                raise Problems([(1, f"version {line[4:].strip()} is not known")])
            continue
        try:
            if line.startswith("title:"):
                if sheet.title or sheet.cues:
                    raise ValueError("the title comes once, before the first cue")
                sheet.title = line[6:].strip()
                continue
            cue = parse_cue(line, number)
            if sheet.cues and cue.number <= sheet.cues[-1].number:
                raise ValueError(f"cue {cue.number} comes after cue {sheet.cues[-1].number}")
            if sheet.cues and cue.time < sheet.cues[-1].time:
                raise ValueError("the time goes back")
            for name, _ in cue.changes:
                if lights is not None and name != OUT and name not in lights:
                    raise ValueError(f"we have no light {name}")
            sheet.cues.append(cue)
        except ValueError as error:
            problems.append((number, str(error)))
    if problems:
        raise Problems(problems)
    return sheet


def load(path):
    return parse(path, read(path))
