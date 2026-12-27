from dataclasses import dataclass, field


@dataclass(frozen=True)
class Place:
    path: str
    line: int
    order: int = field(default=0, compare=False)


@dataclass(frozen=True)
class Problem:
    place: Place
    message: str

    def __str__(self):
        return f"{self.place.path}:{self.place.line}: {self.message}"


@dataclass(frozen=True)
class Text:
    raw: str
    place: Place
    values: dict = field(default_factory=dict, compare=False)


@dataclass
class Heading:
    level: int
    text: Text
    given: Text | None = None
    nodes: list = field(default_factory=list)
    id: str = ""


@dataclass
class Paragraph:
    text: Text
    nodes: list = field(default_factory=list)


@dataclass
class Item:
    text: Text
    nodes: list = field(default_factory=list)


@dataclass
class Listing:
    ordered: bool
    items: list


@dataclass
class Literal:
    lines: list


@dataclass
class Table:
    rows: list


@dataclass
class Contents:
    entries: list = field(default_factory=list)


@dataclass
class Document:
    title: Paragraph | None = None
    blocks: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    notes: list = field(default_factory=list)
