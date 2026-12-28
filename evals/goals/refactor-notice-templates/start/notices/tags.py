import re

TAG = re.compile(r"\\\{\{|\{\{([^\n]*?)\}\}")
ESCAPED = "\\{{"


def tags_in(text, position=0):
    while True:
        tag = TAG.search(text, position)
        if tag is None:
            return
        if tag[0] == ESCAPED:
            position = tag.start() + 3
        else:
            yield tag
            position = tag.end()


def kind(tag):
    text = tag[1].strip()
    if re.match(r"#if\b", text):
        return "if"
    if text in ("/if", "else"):
        return text
    return "unknown" if text[:1] in ("#", "/") else "field"


def plain(name):
    return re.sub("[ _]+", "", name.lower())


def find_value(record, name):
    for key in record:
        if plain(key) == plain(name):
            value = record[key]
            return "" if value is None else str(value).strip()
    return None


def holds(record, tag):
    name, compare, wanted = tag[1].strip()[3:].partition("=")
    value = find_value(record, name)
    if compare:
        return value is not None and value.lower() == wanted.strip().lower()
    return value is not None and value.lower() not in ("", "0", "no", "false")
