import os
import re
import shlex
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
        return [part.strip() for part in text.removeprefix("+").split(",") if part.strip()]
    if name == "viewer":
        command(text)
    return text


def without_comment(line):
    return re.split(r"(?:^|\s)#", line, maxsplit=1)[0].strip()


def command(text):
    try:
        return shlex.split(text)
    except ValueError as error:
        raise ProseError(f"viewer is not a command: {error}")


def show(value):
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(value)
    return str(value)


def project_file():
    here = Path.cwd()
    for folder in (here, *here.parents):
        if (folder / ".prosecheck").is_file():
            return folder / ".prosecheck"
    return here / ".prosecheck"


def my_file():
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "prosecheck" / "config"


def read_file(path, trusted):
    values = {}
    if not path.exists():
        return values
    for number, line in enumerate(files.read(path).splitlines(), 1):
        line = without_comment(line)
        if not line:
            continue
        name, equals, text = (part.strip() for part in line.partition("="))
        if not equals:
            raise ProseError(f"{path}:{number}: expected name = value")
        if name not in DEFAULTS:
            print(f"prosecheck: {path}:{number}: unknown setting {name}", file=sys.stderr)
        elif name == "viewer" and not trusted:
            print(f"prosecheck: {path}:{number}: viewer is ignored here", file=sys.stderr)
        else:
            try:
                parse(name, text)
                values[name] = text
            except ProseError as error:
                raise ProseError(f"{path}:{number}: {error}")
    return values


def variables():
    values = {}
    for name in DEFAULTS:
        variable = f"PROSECHECK_{name.upper()}"
        text = os.environ.get(variable, "").strip()
        if text:
            try:
                parse(name, text)
            except ProseError as error:
                raise ProseError(f"{variable}: {error}")
            values[name] = text
    return values


def layers(flags):
    mine, project = my_file(), project_file()
    yield "my file", mine.parent, read_file(mine, True)
    yield "project file", project.parent, read_file(project, False)
    yield None, Path.cwd(), variables()
    yield "flag", Path.cwd(), flags


def resolve(flags=None):
    values = dict(DEFAULTS)
    sources = {name: ["default"] for name in DEFAULTS}
    bases = {"ignore": [Path.cwd()] * len(DEFAULTS["ignore"]), "word_file": Path.cwd()}
    for source, base, written in layers(flags or {}):
        for name, text in written.items():
            label = source or f"PROSECHECK_{name.upper()}"
            adds = isinstance(DEFAULTS[name], list) and text.startswith("+")
            value = parse(name, text)
            sources[name] = sources[name] + [label] if adds else [label]
            if name == "ignore":
                bases[name] = (bases[name] if adds else []) + [base] * len(value)
            elif name == "word_file":
                bases[name] = base
            values[name] = values[name] + value if adds else value
    return values, sources, bases


def load(args):
    flags = {}
    for name in DEFAULTS:
        value = getattr(args, name)
        if value is not None:
            flags[name] = show(value) if isinstance(value, bool) else value.strip()
    values, _, bases = resolve(flags)
    values["ignore"] = list(zip(bases["ignore"], values["ignore"]))
    if values["word_file"]:
        values["word_file"] = bases["word_file"] / values["word_file"]
    return values


def listing():
    values, sources, _ = resolve()
    for name in DEFAULTS:
        yield f"{name} = {show(values[name])} ({', '.join(sources[name])})"


def lines_of(path):
    return files.read(path).splitlines(keepends=True) if path.exists() else []


def names_setting(line, name):
    return without_comment(line).partition("=")[0].strip() == name


def change(name, text, mine):
    if name not in DEFAULTS:
        raise ProseError(f"unknown setting {name}")
    path = my_file() if mine else project_file()
    if name == "viewer" and not mine and text is not None:
        raise ProseError("viewer can't be set in a project, use --mine")
    lines = lines_of(path)
    places = [number for number, line in enumerate(lines) if names_setting(line, name)]
    if text is None:
        for number in places:
            comment = re.search(r"\s#.*", lines[number], re.S)
            lines[number] = comment.group().lstrip() if comment else ""
        files.replace(path, "".join(lines))
        return
    text = text.strip()
    parse(name, text)
    made = f"{name} = {text}".rstrip()
    if len(made.splitlines()) > 1 or without_comment(made) != made:
        raise ProseError(f"{name} can't hold a line break or a # after a space")
    ending = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    if places:
        old = lines[places[-1]]
        body = old.rstrip("\r\n")
        comment = re.search(r"\s+#.*", body)
        lines[places[-1]] = made + (comment.group() if comment else "") + old[len(body):]
    else:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += ending
        lines.append(made + ending)
    files.replace(path, "".join(lines))
