import os
import re
import sys
from pathlib import Path

from . import files
from .errors import ProseError

DEFAULTS = {"max_length": 100, "words": [], "word_file": "", "ignore": [".git", "node_modules"], "strict": False,
            "viewer": ""}
YES_NO = {"yes": True, "true": True, "on": True, "no": False, "false": False, "off": False}


def parse(name, text):
    default = DEFAULTS[name]
    if isinstance(default, bool):
        if text.lower() not in YES_NO:
            raise ProseError(f"{name} must be yes or no, not {text}")
        return YES_NO[text.lower()]
    if isinstance(default, int):
        if not re.fullmatch(r"[0-9]+", text):
            raise ProseError(f"{name} must be a whole number, not {text}")
        return int(text)
    if isinstance(default, list):
        return [part.strip() for part in text.split(",") if part.strip()]
    return text


def without_comment(line):
    return re.split(r"(?:^|\s)#", line, maxsplit=1)[0].strip()


def read_file(path):
    values = {}
    for number, line in enumerate(files.read(path).splitlines(), 1):
        line = without_comment(line)
        if not line:
            continue
        name, equals, text = (part.strip() for part in line.partition("="))
        if not equals:
            raise ProseError(f"{path}:{number}: expected name = value")
        if name not in DEFAULTS:
            print(f"prosecheck: {path}:{number}: unknown setting {name}", file=sys.stderr)
        elif name == "viewer":
            print(f"prosecheck: {path}:{number}: viewer is ignored here", file=sys.stderr)
        else:
            try:
                values[name] = parse(name, text)
            except ProseError as error:
                raise ProseError(f"{path}:{number}: {error}")
    return values


def load(args):
    values = dict(DEFAULTS)
    project = Path(".prosecheck")
    if project.exists():
        values.update(read_file(project))
    values["viewer"] = os.environ.get("PROSECHECK_VIEWER", "")
    if args.max_length is not None:
        values["max_length"] = args.max_length
    if args.strict:
        values["strict"] = True
    return values
