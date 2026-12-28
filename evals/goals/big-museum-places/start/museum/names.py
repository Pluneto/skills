import re
import unicodedata


def tidy(text):
    return " ".join(text.split())


def levels(path):
    found = [tidy(level) for level in path.split("/")]
    if not all(found):
        raise ValueError(f"'{path}' is not a place")
    return found


def key(path):
    return tuple(level.casefold() for level in levels(path))


def shown(parts):
    return " / ".join(parts)


def natural(text):
    return [(0, int(part), "") if part.isdigit() else (1, 0, part) for part in re.findall(r"\d+|\D+", text.casefold())]


def plain(text):
    letters = unicodedata.normalize("NFD", text.casefold())
    return "".join(letter for letter in letters if not unicodedata.combining(letter))
