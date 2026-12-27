import re
from pathlib import Path

from folio.model import Document, Heading, Item, Listing, Literal, Paragraph, Place, Problem, Text

FENCE = "----"
TITLE = re.compile(r"= +(\S.*?)(?: +=)?")
HEADING = re.compile(r"(={2,4}) +(\S.*?)(?: +=+)?")
VALUE = re.compile(r":([a-z][a-z0-9-]*)(?::| *=)(?: +(.*))?")
ITEM = re.compile(r"([*.]) +(\S.*)")


class FolioError(Exception):
    pass


def load(path):
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise FolioError(f"{path}: {getattr(error, 'strerror', None) or 'is not UTF-8'}") from None
    return [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]


def starts_block(line):
    return line == FENCE or line.startswith("//") or any(p.fullmatch(line) for p in (HEADING, VALUE, ITEM))


class Reader:
    def __init__(self, path):
        self.path, self.lines = str(path), load(path)
        self.document, self.values = Document(), {}

    def place(self, index):
        return Place(self.path, index + 1)

    def text(self, raw, index):
        return Text(raw, self.place(index), dict(self.values))

    def problem(self, index, message):
        self.document.problems.append(Problem(self.place(index), message))

    def read(self):
        index, first = 0, True
        while index < len(self.lines):
            line = self.lines[index]
            if not line or line.startswith("//"):
                index += 1
                continue
            index, first = self.block(index, line, first), False
        return self.document

    def block(self, index, line, first):
        blocks = self.document.blocks
        if first and (match := TITLE.fullmatch(line)):
            self.document.title = Paragraph(self.text(match[1], index))
            return index + 1
        if match := VALUE.fullmatch(line):
            self.values[match[1]] = match[2] or ""
            return index + 1
        if match := HEADING.fullmatch(line):
            blocks.append(Heading(len(match[1]), self.text(match[2], index)))
            return index + 1
        if line == FENCE:
            return self.literal(index)
        if ITEM.fullmatch(line):
            return self.listing(index)
        return self.paragraph(index)

    def literal(self, start):
        for index in range(start + 1, len(self.lines)):
            if self.lines[index] == FENCE:
                self.document.blocks.append(Literal(self.lines[start + 1:index]))
                return index + 1
        self.problem(start, "this ---- is never closed")
        return len(self.lines)

    def listing(self, index):
        sign, items = self.lines[index][0], []
        while index < len(self.lines) and (match := ITEM.fullmatch(self.lines[index])) and match[1] == sign:
            items.append(Item(self.text(match[2], index)))
            index += 1
        self.document.blocks.append(Listing(sign == ".", items))
        return index

    def paragraph(self, start):
        index = start + 1
        while index < len(self.lines) and self.lines[index] and not starts_block(self.lines[index]):
            index += 1
        lines = self.lines[start:index]
        if lines[0].startswith("\\") and starts_block(lines[0][1:]) and lines[0][1] not in "*\\":
            lines[0] = lines[0][1:]
        self.document.blocks.append(Paragraph(self.text(" ".join(lines), start)))
        return index
