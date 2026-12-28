import os
import tempfile
from fnmatch import fnmatch
from pathlib import Path

from .errors import ProseError

SUFFIXES = {".txt", ".md"}


def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise ProseError(f"cannot read {path}: {error}")


def replace(path, text):
    target = Path(os.path.realpath(path))
    target.parent.mkdir(parents=True, exist_ok=True)
    mode = target.stat().st_mode & 0o777 if target.exists() else 0o644
    handle, temp = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".")
    with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
        out.write(text)
    os.chmod(temp, mode)
    os.replace(temp, target)


def ignored(path, patterns):
    return any(fnmatch(os.path.relpath(path, base), os.path.normpath(pattern)) if "/" in pattern else fnmatch(path.name, pattern)
               for base, pattern in patterns)


def walk(folder, patterns):
    for path in sorted(folder.iterdir()):
        if ignored(path, patterns):
            continue
        if path.is_dir():
            yield from walk(path, patterns)
        elif path.suffix in SUFFIXES:
            yield path


def find(names, patterns):
    for name in names or ["."]:
        path = Path(name)
        if path.is_dir():
            yield from walk(path, patterns)
        elif path.exists():
            yield path
        else:
            raise ProseError(f"no file {name}")
