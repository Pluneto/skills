from collections import namedtuple

from .compile import Field, If, Text, compiled
from .tags import NO, plain

Rendered = namedtuple("Rendered", "text missing")


def values_of(record):
    values = {}
    for name, value in record.items():
        if isinstance(name, str):
            values.setdefault(plain(name), value)
    return values


def as_text(value):
    return "" if value is None else str(value).strip()


class Page:
    def __init__(self, line_end):
        self.line_end = line_end
        self.done, self.line = [], []
        self.fields = False
        self.missing = {}

    def end_line(self):
        line = "".join(self.line)
        if not self.fields or line.strip():
            self.done.append(line)
        self.line, self.fields = [], False

    def fill(self, parts, scopes):
        waiting = [within(parts, scopes)]
        while waiting:
            for part, scopes in waiting[-1]:
                if type(part) is Text:
                    self.text(part)
                elif type(part) is Field:
                    self.field(part, look_up(scopes, part.key))
                else:
                    waiting.append(chosen(part, scopes))
                    break
            else:
                waiting.pop()

    def text(self, part):
        if part.head:
            self.line.append(part.head)
            self.end_line()
            self.done.append(part.middle)
        if part.tail:
            self.line.append(part.tail)

    def field(self, part, value):
        self.fields = True
        text = as_text(value) or part.fallback
        if not text and value is LACKING:
            self.missing[part.name] = True
            text = part.raw
        elif len(lines := text.splitlines()) > 1:
            column = len("".join(self.line).rpartition("\n")[2])
            text = (self.line_end + " " * column).join(lines)
        self.line.append(text)


def within(parts, scopes):
    return ((part, scopes) for part in parts)


def chosen(part, scopes):
    value = look_up(scopes, part.key)
    if type(part) is If:
        return within(part.yes if holds(part, value) else part.no, scopes)
    if not isinstance(value, (list, tuple)) or not value:
        return within(part.no, scopes)
    return ((inner, around) for around in item_scopes(value, scopes) for inner in part.yes)


def item_scopes(items, scopes):
    for number, item in enumerate(items, 1):
        yield [{"number": number, **values_of(item)}, *scopes]


class Lacking:
    def __str__(self):
        return ""


LACKING = Lacking()


def look_up(scopes, key):
    for scope in scopes:
        if key in scope:
            return scope[key]
    return LACKING


def holds(part, value):
    if value is LACKING:
        return False
    if part.wanted is not None:
        return as_text(value).lower() == part.wanted
    return value != [] and as_text(value).lower() not in NO


def render(template, record):
    template = compiled(template)
    page = Page(template.line_end)
    page.fill(template.parts, [values_of(record)])
    page.end_line()
    return Rendered("".join(page.done), list(page.missing))


def render_all(template, records):
    for record in records:
        yield render(template, record)
