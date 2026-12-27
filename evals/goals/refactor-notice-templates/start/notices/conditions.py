from .tags import holds, kind, tags_in


def taken_by(template, tag):
    start, end = tag.span()
    line_start = template.rfind("\n", 0, start) + 1
    line_end = template.find("\n", end) + 1 or len(template)
    if template[line_start:start].strip() or template[end:line_end].strip():
        return start, end
    return line_start, line_end


def next_condition(template, start, end):
    depth, opened, middle = 0, None, None
    for tag in tags_in(template, start):
        if tag.start() >= end:
            return None
        what = kind(tag)
        if what == "if":
            depth += 1
            opened = opened or tag
        elif what == "else" and depth == 1:
            middle = tag
        elif what == "/if":
            depth -= 1
            if depth == 0:
                return opened, middle, tag
    return None


def resolve(template, record, start=0, end=None):
    end = len(template) if end is None else end
    page = ""
    while True:
        found = next_condition(template, start, end)
        if found is None:
            return page + template[start:end]
        opened, middle, closed = found
        begin, yes_start = taken_by(template, opened)
        yes_end, following = taken_by(template, closed)
        no_start = no_end = yes_end
        if middle:
            yes_end, no_start = taken_by(template, middle)
        page += template[start:begin]
        if holds(record, opened):
            page += resolve(template, record, yes_start, yes_end)
        else:
            page += resolve(template, record, no_start, no_end)
        start = following
