import re
from collections import namedtuple

from .check import check
from .conditions import resolve
from .tags import ESCAPED, TAG, find_value

Rendered = namedtuple("Rendered", "text missing")


def line_end_of(template):
    return "\r\n" if template.partition("\n")[0].endswith("\r") else "\n"


def fill_line(line, record, missing, line_end):
    position = fields = 0
    while True:
        tag = TAG.search(line, position)
        if tag is None:
            break
        before = line[:tag.start()]
        if tag[0] == ESCAPED:
            line = before + line[tag.start() + 1:]
            position = len(before) + 2
            continue
        fields += 1
        name, _, fallback = tag[1].partition("|")
        value = find_value(record, name) or fallback.strip()
        if not value and find_value(record, name) is None:
            if name.strip() not in missing:
                missing.append(name.strip())
            position = tag.end()
            continue
        column = len(before) - (before.rfind("\n") + 1)
        value = (line_end + " " * column).join(value.splitlines())
        line = before + value + line[tag.end():]
        position = len(before) + len(value)
    return "" if fields and not line.strip() else line


def render(template, record):
    check(template)
    missing, page = [], ""
    for line in re.findall(r"[^\n]*\n|[^\n]+", resolve(template, record)):
        page += fill_line(line, record, missing, line_end_of(template))
    return Rendered(page, missing)


def render_all(template, records):
    for record in records:
        yield render(template, record)
