import re
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path

from folio.model import Place, Problem

FENCE = "----"
TITLE = re.compile(r"= +(\S.*?)(?: +=)?")
HEADING = re.compile(r"(={2,4}) +(\S.*?)(?: +=+)?")
VALUE = re.compile(r":([a-z][a-z0-9-]*)(?::| *=)(?: +(.*))?")
WHEN = re.compile(r"(when|unless)::([a-z][a-z0-9-]*)\[\]")
END = "end::[]"
INCLUDE = re.compile(r"include::(\S.*?)\[(?:\+([0-9]))?\]")
DEEPEST = 4


class FolioError(Exception):
    pass


@dataclass
class Line:
    kind: str
    text: str
    place: Place
    values: dict = field(default_factory=dict)
    level: int = 0


def load(path):
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise FolioError(f"{path}: {getattr(error, 'strerror', None) or 'is not UTF-8'}") from None
    return [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]


def is_flow(line):
    return line == END or bool(WHEN.fullmatch(line) or INCLUDE.fullmatch(line))


class Flow:
    def __init__(self, chosen, problems):
        self.chosen, self.values, self.problems = chosen, dict(chosen), problems
        self.order = count()

    def problem(self, place, message):
        self.problems.append(Problem(place, message))

    def file(self, path, down=0, above=(), lines=None):
        lines = load(path) if lines is None else lines
        above, waiting, fence, first = (*above, Path(path).resolve()), [], None, True
        for number, raw in enumerate(lines, 1):
            place = Place(str(path), number, next(self.order))
            shown = all(state for _, state in waiting)
            if fence:
                if raw == FENCE:
                    fence = None
                if shown:
                    yield Line("fence" if raw == FENCE else "literal", raw, place)
            elif raw == FENCE:
                fence, first = place, first and not shown
                if shown:
                    yield Line("fence", raw, place)
            elif raw.startswith("//"):
                if shown:
                    yield Line("break", "", place)
            elif match := WHEN.fullmatch(raw):
                waiting.append((place, (match[2] in self.values) == (match[1] == "when")))
            elif raw == END:
                if waiting:
                    waiting.pop()
                else:
                    self.problem(place, "this end belongs to no when")
            elif not shown:
                continue
            elif not raw:
                yield Line("break", "", place)
            else:
                yield from self.shown(path, raw, place, down, above, first)
                first = False
        if fence and all(state for _, state in waiting):
            self.problem(fence, "this ---- is never closed")
        for place, _ in waiting:
            self.problem(place, "this is never closed with end::[]")

    def shown(self, path, raw, place, down, above, first):
        title = TITLE.fullmatch(raw) if first else None
        heading = HEADING.fullmatch(raw)
        if title and len(above) == 1:
            yield Line("title", title[1], place, dict(self.values))
        elif title or heading:
            level = down + (2 if title else len(heading[1]))
            if level > DEEPEST:
                self.problem(place, f"this section is too deep, {DEEPEST} is the deepest level")
            yield Line("heading", title[1] if title else heading[2], place, dict(self.values), min(level, DEEPEST))
        elif match := VALUE.fullmatch(raw):
            if match[1] not in self.chosen:
                self.values[match[1]] = match[2] or ""
            yield Line("break", "", place)
        elif match := INCLUDE.fullmatch(raw):
            yield Line("break", "", place)
            yield from self.include(Path(path).parent / match[1], place, down + int(match[2] or 0), above)
            yield Line("break", "", place)
        else:
            yield Line("line", raw, place, dict(self.values))

    def include(self, target, place, down, above):
        if target.resolve() in above:
            self.problem(place, f"{target} includes itself")
            return
        try:
            lines = load(target)
        except FolioError as error:
            self.problem(place, str(error))
            return
        yield from self.file(target, down, above, lines)
