from collections import namedtuple
from functools import lru_cache

from .check import TemplateError
from .tags import ESCAPED, TAG, kind, plain

Text = namedtuple("Text", "head middle tail")
Field = namedtuple("Field", "raw key name fallback")
If = namedtuple("If", "key wanted yes no")
Each = namedtuple("Each", "key yes no")
Template = namedtuple("Template", "parts line_end")


class Block:
    def __init__(self, what, line, text):
        self.what, self.line, self.text = what, line, text
        self.yes, self.no = [], None

    @property
    def parts(self):
        return self.yes if self.no is None else self.no

    def finished(self):
        name = self.text[len(self.what) + 1:]
        if self.what == "each":
            return Each(plain(name.strip()), tuple(self.yes), tuple(self.no or ()))
        name, compare, wanted = name.partition("=")
        return If(plain(name.strip()), wanted.strip().lower() if compare else None, tuple(self.yes), tuple(self.no or ()))


def taken_by(source, tag):
    start, end = tag.span()
    line_start = source.rfind("\n", 0, start) + 1
    line_end = source.find("\n", end) + 1 or len(source)
    if source[line_start:start].strip() or source[end:line_end].strip():
        return start, end
    return line_start, line_end


def split(text):
    first, last = text.find("\n") + 1, text.rfind("\n") + 1
    return Text(text[:first], text[first:last], text[last:])


def add_text(parts, text):
    if text:
        parts.append(split(text))


@lru_cache(maxsize=32)
def compiled(source):
    page = Block("", 0, "")
    opened = [page]
    position = done = 0
    while tag := TAG.search(source, position):
        if tag[0] == ESCAPED:
            add_text(opened[-1].parts, source[done:tag.start()])
            done, position = tag.start() + 1, tag.start() + 3
            continue
        text = tag[1].strip()
        what = kind(text)
        start, end = tag.span() if what == "field" else taken_by(source, tag)
        block = opened[-1]
        add_text(block.parts, source[done:start])
        done, position = end, tag.end()
        if what == "field":
            name, _, fallback = tag[1].partition("|")
            block.parts.append(Field(tag[0], plain(name.strip()), name.strip(), fallback.strip()))
            continue
        line = source.count("\n", 0, tag.start()) + 1
        if what == "unknown":
            raise TemplateError(line, f"unknown tag {{{{{text}}}}}")
        if what in ("if", "each"):
            opened.append(Block(what, line, text))
        elif what == "else":
            if block is page:
                raise TemplateError(line, "{{else}} without {{#if}}")
            if block.no is not None:
                raise TemplateError(line, "second {{else}}")
            block.no = []
        else:
            if block.what != what[1:]:
                raise TemplateError(line, f"{{{{{what}}}}} without {{{{#{what[1:]}}}}}")
            opened.pop()
            opened[-1].parts.append(block.finished())
    if len(opened) > 1:
        raise TemplateError(opened[-1].line, f"{{{{#{opened[-1].what}}}}} is never closed")
    add_text(page.parts, source[done:])
    return Template(tuple(page.yes), "\r\n" if source.partition("\n")[0].endswith("\r") else "\n")
