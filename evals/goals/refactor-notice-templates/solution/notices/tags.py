import re

TAG = re.compile(r"\\\{\{|\{\{([^\n]*?)\}\}")
ESCAPED = "\\{{"
NO = ("", "0", "no", "false")


def kind(text):
    opened = re.match(r"#(if|each)\b", text)
    if opened:
        return opened[1]
    if text in ("/if", "/each", "else"):
        return text
    return "unknown" if text[:1] in ("#", "/") else "field"


def plain(name):
    return re.sub("[ _]+", "", name.lower())
