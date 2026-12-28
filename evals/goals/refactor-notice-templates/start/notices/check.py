from .tags import kind, tags_in


class TemplateError(Exception):
    pass


def check(template):
    opened = []
    for tag in tags_in(template):
        what = kind(tag)
        line = template[:tag.start()].count("\n") + 1
        if what == "unknown":
            raise TemplateError(f"line {line}: unknown tag {{{{{tag[1].strip()}}}}}")
        if what == "if":
            opened.append([line, False])
        elif what != "field" and not opened:
            raise TemplateError(f"line {line}: {{{{{what}}}}} without {{{{#if}}}}")
        elif what == "/if":
            opened.pop()
        elif what == "else":
            if opened[-1][1]:
                raise TemplateError(f"line {line}: second {{{{else}}}}")
            opened[-1][1] = True
    if opened:
        raise TemplateError(f"line {opened[-1][0]}: {{{{#if}}}} is never closed")
