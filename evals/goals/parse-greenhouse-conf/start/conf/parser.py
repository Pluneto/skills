import re
from dataclasses import dataclass
from pathlib import Path

NAME = r"[A-Za-z0-9_-]+"
SECTION = re.compile(rf"\[\s*({NAME}(?:\.{NAME})*)\s*\]\s*(?:[#;].*)?")
SETTING = re.compile(rf"({NAME})\s*[=:](.*)")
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


def is_comment(line):
    return line.lstrip().startswith(("#", ";"))


def without_comment(text):
    return re.split(r"(?:^|[ \t])#", text, maxsplit=1)[0].strip()


def read_value(text, where):
    text = text.strip()
    if not text.startswith('"'):
        return without_comment(text)
    match = QUOTED.fullmatch(text)
    if not match:
        raise ConfError(f"{where}: the quotes don't match")
    return re.sub(r"\\.", lambda m: ESCAPES.get(m[0], m[0]), match[1])


def parse(text, path=""):
    settings, section, open_ = [], "", False
    for number, line in enumerate(text.split("\n"), 1):
        where = f"{path}:{number}"
        line = line.rstrip("\r")
        if not line.strip() or is_comment(line):
            continue
        if line[0] in " \t":
            if not open_:
                raise ConfError(f"{where}: this line goes on with nothing")
            last = settings[-1]
            value = f"{last.value} {without_comment(line)}".strip()
            settings[-1] = Setting(last.key, value, last.path, last.line)
        elif match := SECTION.fullmatch(line):
            section, open_ = match[1].lower() + ".", False
        elif match := SETTING.fullmatch(line):
            settings.append(Setting(section + match[1].lower(), read_value(match[2], where), path, number))
            open_ = True
        else:
            raise ConfError(f"{where}: neither a section nor a setting")
    return settings


def load(path):
    try:
        return parse(Path(path).read_bytes().decode("utf-8"), str(path))
    except (OSError, UnicodeDecodeError) as error:
        raise ConfError(f"{path}: {getattr(error, 'strerror', None) or 'is not UTF-8'}") from None


def effective(settings):
    found = {}
    for setting in settings:
        found[setting.key] = setting
    return found
