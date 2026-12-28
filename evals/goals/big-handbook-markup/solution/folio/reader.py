import re

from folio.flow import FENCE, HEADING, VALUE, Flow, is_flow
from folio.model import Contents, Document, Heading, Item, Listing, Literal, Paragraph, Problem, Table, Text

ITEM = re.compile(r"([*.]) +(\S.*)")
GIVEN = re.compile(r"\[\[([a-z0-9-]+)\]\]")
EDGE = "|==="
CONTENTS = "toc::[]"


def starts_block(line):
    return line in (EDGE, CONTENTS) or bool(ITEM.fullmatch(line) or GIVEN.fullmatch(line))


def is_sign(line):
    return (starts_block(line) or line == FENCE or line.startswith("//") or is_flow(line)
            or bool(HEADING.fullmatch(line) or VALUE.fullmatch(line)))


def without_backslash(line):
    if line.startswith("\\") and line[1:2] not in ("*", "\\") and is_sign(line[1:]):
        return line[1:]
    return line


class Reader:
    def __init__(self, path, chosen=None):
        self.document = Document()
        self.lines = list(Flow(chosen or {}, self.document.problems).file(path))

    def problem(self, place, message):
        self.document.problems.append(Problem(place, message))

    def read(self):
        index = 0
        while index < len(self.lines):
            index = self.block(index, self.lines[index])
        return self.document

    def text(self, line, raw=None):
        return Text(line.text if raw is None else raw, line.place, line.values)

    def block(self, index, line):
        blocks = self.document.blocks
        if line.kind == "title":
            self.document.title = Paragraph(self.text(line))
        elif line.kind == "heading":
            blocks.append(Heading(line.level, self.text(line)))
        elif line.kind == "fence":
            return self.literal(index)
        elif line.kind == "line":
            if ITEM.fullmatch(line.text):
                return self.listing(index)
            if line.text == EDGE:
                return self.table(index)
            if line.text == CONTENTS:
                blocks.append(Contents())
            elif GIVEN.fullmatch(line.text):
                return self.given(index, line)
            else:
                return self.paragraph(index)
        return index + 1

    def given(self, index, line):
        following = self.lines[index + 1] if index + 1 < len(self.lines) else None
        if not following or following.kind != "heading":
            self.problem(line.place, f"{line.text} has to stand right above a heading")
            return index + 1
        self.document.blocks.append(Heading(following.level, self.text(following), self.text(line, line.text[2:-2])))
        return index + 2

    def literal(self, index):
        start = index = index + 1
        while index < len(self.lines) and self.lines[index].kind == "literal":
            index += 1
        if index < len(self.lines) and self.lines[index].kind == "fence":
            self.document.blocks.append(Literal([line.text for line in self.lines[start:index]]))
            index += 1
        return index

    def listing(self, index):
        sign, items = self.lines[index].text[0], []
        while index < len(self.lines) and self.lines[index].kind == "line":
            match = ITEM.fullmatch(self.lines[index].text)
            if not match or match[1] != sign:
                break
            items.append(Item(self.text(self.lines[index], match[2])))
            index += 1
        self.document.blocks.append(Listing(sign == ".", items))
        return index

    def table(self, start):
        rows = []
        for index in range(start + 1, len(self.lines)):
            line = self.lines[index]
            if line.kind == "line" and line.text == EDGE:
                self.document.blocks.append(Table(rows))
                return index + 1
            if line.kind == "line" and line.text.startswith("|"):
                cells = [cell.strip() for cell in re.findall(r"\|((?:\\.|[^|\\]|\\$)*)", line.text)]
                rows.append([Item(self.text(line, cell)) for cell in cells])
                if len(cells) != len(rows[0]):
                    self.problem(line.place, f"this row has {len(cells)} cells, the header has {len(rows[0])}")
            elif line.kind != "break":
                break
        self.problem(self.lines[start].place, "this table is never closed")
        return start + 1

    def paragraph(self, start):
        index = start + 1
        while index < len(self.lines) and self.lines[index].kind == "line" and not starts_block(self.lines[index].text):
            index += 1
        raw = " ".join(without_backslash(line.text) for line in self.lines[start:index])
        self.document.blocks.append(Paragraph(self.text(self.lines[start], raw)))
        return index
