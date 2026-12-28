import os
import posixpath
import re

from . import links, notes
from .notes import JotError


def source(name):
    path = posixpath.normpath(name)
    if (notes.folder() / notes.note_path(path)).is_file():
        return notes.note_path(path)
    if path != "." and path in notes.files() and (notes.folder() / path).is_dir():
        return path
    raise JotError(f"no note or folder {name}")


def destination(old, name):
    if name.endswith("/"):
        name = posixpath.join(name, posixpath.basename(old))
    path = posixpath.normpath(notes.note_path(name))
    if not old.endswith(".md") or (notes.folder() / old).is_dir():
        path = posixpath.normpath(name)
    if any(part.startswith(".") for part in path.split("/")):
        raise JotError(f"{name} is outside the notes")
    if path.startswith(old + "/"):
        raise JotError(f"{old} can't go into itself")
    target = notes.folder() / path
    if os.path.lexists(target) and not (path != old and path.lower() == old.lower()
                                        and target.samefile(notes.folder() / old)):
        raise JotError(f"{path} exists already")
    for parent in target.parents:
        if parent.exists() and not parent.is_dir():
            raise JotError(f"{parent} is not a folder")
    return path


def name_target(files, note, wanted, link):
    path = wanted.removesuffix(".md")
    if "/" in link.target:
        return path
    short = posixpath.basename(path)
    found = links.resolve(files, note, links.Link("name", 0, 0, short, short))
    return short if found == wanted else path


def path_target(note, wanted, link):
    path = posixpath.relpath(wanted, posixpath.dirname(note) or ".")
    if link.target.endswith("/"):
        path += "/"
    if link.kind == "angle":
        return path
    return re.sub(r"[ ()<>%#]", lambda found: f"%{ord(found[0]):02X}", path)


def updated(text, before, after, moved, note):
    pieces, done = [], 0
    new_note = moved(note)
    for link in links.find(text):
        old_target = links.resolve(before, note, link)
        if old_target is None or links.resolve(after, new_note, link) == moved(old_target):
            continue
        wanted = moved(old_target)
        new = name_target(after, new_note, wanted, link) if link.kind == "name" else path_target(new_note, wanted, link)
        pieces += [text[done:link.start], new]
        done = link.end
    return "".join(pieces) + text[done:]


def move(old_name, new_name, dry_run):
    old = source(old_name)
    new = destination(old, new_name)

    def moved(path):
        return new + path[len(old):] if path == old or path.startswith(old + "/") else path
    before = notes.files()
    after = {moved(path) for path in before}
    folder = posixpath.dirname(new)
    while folder:
        after.add(folder)
        folder = posixpath.dirname(folder)
    changes = {}
    for note in notes.notes():
        text = notes.read(note)
        changed = updated(text, before, after, moved, note)
        if changed != text:
            changes[note] = changed
    if dry_run:
        return list(changes)
    (notes.folder() / new).parent.mkdir(parents=True, exist_ok=True)
    os.rename(notes.folder() / old, notes.folder() / new)
    for note, text in changes.items():
        notes.write(moved(note), text)
    pinned = notes.pins()
    if [moved(path) for path in pinned] != pinned:
        notes.save_pins([moved(path) for path in pinned])
    return [f"{old} -> {new}"]
