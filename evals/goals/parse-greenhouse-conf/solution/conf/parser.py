import os
import re
from dataclasses import dataclass
from pathlib import Path

NAME = r"[A-Za-z0-9_-]+"
SECTION = re.compile(rf"\[\s*({NAME}(?:\.{NAME})*)\s*\]\s*(?:[#;].*)?")
SETTING = re.compile(rf"({NAME})\s*[=:](.*)")
INCLUDE = re.compile(r"include[ \t]+(.*)", re.IGNORECASE)
COMMENT = re.compile(r"(?:^|[ \t])#")
QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"\s*(?:#.*)?')
ESCAPES = {'\\"': '"', "\\\\": "\\", "\\n": "\n"}


class ConfError(Exception):
    pass


@dataclass(frozen=True)
class Setting:
    key: str
    value: str
    path: str
    line: int


@dataclass
class Item:
    kind: str
    section: str
    lines: list
    key: str = ""
    value: str = ""


def is_comment(line):
    return line.lstrip().startswith(("#", ";"))


def without_comment(text):
    return COMMENT.split(text, maxsplit=1)[0].strip()


def read_value(text, where):
    text = text.strip()
    if not text.startswith('"'):
        return without_comment(text)
    match = QUOTED.fullmatch(text)
    if not match:
        raise ConfError(f"{where}: the quotes don't match")
    return re.sub(r"\\.", lambda m: ESCAPES.get(m[0], m[0]), match[1])


def scan(text, path=""):
    items, section, open_ = [Item("section", "", [0])], "", False
    for number, line in enumerate(text.split("\n"), 1):
        where = f"{path}:{number}"
        line = line.rstrip("\r")
        if not line.strip() or is_comment(line):
            continue
        if line[0] in " \t":
            if not open_:
                raise ConfError(f"{where}: this line goes on with nothing")
            last = items[-1]
            last.value = f"{last.value} {without_comment(line)}".strip()
            last.lines.append(number)
        elif match := SECTION.fullmatch(line):
            section, open_ = match[1].lower(), False
            items.append(Item("section", section, [number]))
        elif match := SETTING.fullmatch(line):
            key = f"{section}.{match[1].lower()}" if section else match[1].lower()
            items.append(Item("setting", section, [number], key, read_value(match[2], where)))
            open_ = True
        elif (match := INCLUDE.fullmatch(line)) and (target := read_value(match[1], where)):
            items.append(Item("include", section, [number], value=target))
            open_ = False
        else:
            raise ConfError(f"{where}: neither a section nor a setting")
    return items


def expand(items, path, parents=()):
    settings, parents = [], (*parents, Path(path).resolve())
    for item in items:
        if item.kind == "setting":
            settings.append(Setting(item.key, item.value, path, item.lines[0]))
        elif item.kind == "include":
            where = f"{path}:{item.lines[0]}"
            target = os.path.join(os.path.dirname(path), item.value)
            if Path(target).resolve() in parents:
                raise ConfError(f"{where}: {target} includes itself")
            try:
                text = read_text(target)
            except ConfError as error:
                raise ConfError(f"{where}: {error}") from None
            settings += expand(scan(text, target), target, parents)
    return settings


def parse(text, path=""):
    return expand(scan(text, path), path)


def read_text(path):
    try:
        return Path(path).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ConfError(f"{path}: {getattr(error, 'strerror', None) or 'is not UTF-8'}") from None


def load(path):
    return parse(read_text(path), str(path))


def effective(settings):
    found = {}
    for setting in settings:
        found[setting.key] = setting
    return found
