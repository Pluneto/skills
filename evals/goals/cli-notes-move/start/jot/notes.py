import json
import os
from pathlib import Path


class JotError(Exception):
    pass


def folder():
    return Path(os.environ.get("JOT", "notes"))


def files():
    found = {"."}
    for here, folders, names in os.walk(folder()):
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in [*folders, *names]:
            if not name.startswith("."):
                found.add((Path(here) / name).relative_to(folder()).as_posix())
    return found


def notes():
    return sorted(path for path in files() if path.endswith(".md") and (folder() / path).is_file())


def note_path(name):
    path = Path(name if name.endswith(".md") else name + ".md")
    if path.is_absolute() or ".." in path.parts:
        raise JotError(f"{name} is outside the notes folder")
    return path.as_posix()


def existing(name):
    path = note_path(name)
    if path not in notes():
        raise JotError(f"no note {name}")
    return path


def read(path):
    with open(folder() / path, encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(folder() / path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def new(name):
    path = note_path(name)
    if (folder() / path).exists():
        raise JotError(f"{name} exists already")
    (folder() / path).parent.mkdir(parents=True, exist_ok=True)
    write(path, f"# {Path(path).stem}\n")
    return path


def pins():
    path = folder() / ".jot" / "pins.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def save_pins(paths):
    path = folder() / ".jot" / "pins.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(paths, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
