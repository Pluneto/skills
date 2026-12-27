import os
import re

from . import library
from .library import PhotoboxError

FIELDS = re.compile(r"\{([^{}]*)\}")
KNOWN = {"date", "time", "camera", "title"}
LONGEST = 80


def template(text):
    unknown = set(FIELDS.findall(text)) - KNOWN
    if unknown or "{" in FIELDS.sub("", text) or "}" in FIELDS.sub("", text):
        raise ValueError(text)
    return text


def filled(text, photo, entry):
    taken = library.taken_at(entry)
    values = {"date": taken and taken.strftime("%Y-%m-%d"), "time": taken and taken.strftime("%H%M%S"),
              "camera": entry.get("camera"), "title": entry.get("title")}

    def value(match):
        if not values[match[1]]:
            raise PhotoboxError(f"{photo} has no {'time' if match[1] in ('date', 'time') else match[1]}")
        return values[match[1]]
    return FIELDS.sub(value, text)


def safe(name, room=LONGEST):
    name = re.sub(r'[/\\:*?"<>|\x00-\x1f\x7f]', "_", name).strip(" .")
    return name[:room].strip(" .")


def slot(name, number):
    ending = "" if number == 1 else f"-{number}"
    return safe(name, LONGEST - len(ending)) + ending


def natural(name):
    return [int(part) if part.isdigit() else part for part in re.split(r"([0-9]+)", name)]


def order(photo, name, label):
    stem = library.file_of(photo).stem
    number = re.search(r"-([0-9]+)$", stem)
    for wanted in (1, int(number[1]) if number else 1):
        if stem.lower() == slot(name, wanted).lower():
            return natural(label), wanted
    return natural(stem), 0


def companion_target(companion, photo, new):
    old = library.file_of(photo)
    base = new.name if companion.stem.lower() == old.name.lower() else new.stem
    return new.with_name(base + companion.suffix)


def file_moves(renames):
    moves = {}
    for photo, new in renames.items():
        target = library.file_of(new)
        moves[library.file_of(photo)] = target
        for companion in library.companions(photo):
            moves.setdefault(companion, companion_target(companion, photo, target))
    return moves


def claimed(path):
    yield path.name.lower()
    if path.suffix.lower() in library.COMPANION_ENDINGS:
        yield path.stem.lower()
        path = path.with_suffix("")
    if path.suffix.lower() in library.PHOTO_ENDINGS:
        yield path.stem.lower()


def plan(data, text, photos):
    photos = sorted(set(photos)) or sorted(data["photos"])
    names = {}
    for photo in photos:
        entry = library.get(data, photo)
        if not library.file_of(photo).is_file():
            raise PhotoboxError(f"missing file: {photo}")
        names[photo] = safe(filled(text, photo, entry))
        if not names[photo]:
            raise PhotoboxError(f"no name left for {photo}")
    moving = set(file_moves({photo: photo for photo in photos}))
    used = {}
    for parent in {library.file_of(photo).parent for photo in photos}:
        entries = {library.file_of(photo) for photo in data["photos"]}
        others = {path for path in {*parent.iterdir(), *entries} if path.parent == parent and path not in moving}
        used[parent] = {name for path in others for name in claimed(path)}

    groups = {}
    for photo in photos:
        groups.setdefault((library.file_of(photo).parent, names[photo].lower()), []).append(photo)

    def rank(photo, label):
        taken = library.taken_at(data["photos"][photo])
        return taken is None, taken.timestamp() if taken else 0, order(photo, names[photo], label), photo

    def take(photo, number):
        path = library.file_of(photo)
        stem = slot(names[photo], number)
        needed = {stem.lower(), (stem + path.suffix).lower()}
        if needed & used[path.parent]:
            return False
        used[path.parent] |= needed
        new = path.with_name(stem + path.suffix).relative_to(library.folder()).as_posix()
        if new != photo:
            renames[photo] = new
        return True
    renames, waiting = {}, []
    for (_, label), group in sorted(groups.items()):
        group.sort(key=lambda photo: rank(photo, label))
        waiting += group[1:] if take(group[0], 1) else group
    for photo in waiting:
        number = 2
        while not take(photo, number):
            number += 1
    return dict(sorted(renames.items()))


def move_files(moves, then):
    if len({str(new).lower() for new in moves.values()}) < len(moves):
        raise PhotoboxError("two files would get the same name, nothing was renamed")
    for old, new in moves.items():
        if new not in moves and os.path.lexists(new):
            raise PhotoboxError(f"{new} is in the way")
    parked = {old: old.with_name(f".photobox-{os.getpid()}-{number}") for number, old in enumerate(moves)}
    steps = [(old, parked[old]) for old in moves] + [(parked[old], new) for old, new in moves.items()]
    done = []
    try:
        for source, target in steps:
            os.rename(source, target)
            done.append((source, target))
        then()
    except OSError as error:
        for source, target in reversed(done):
            os.rename(target, source)
        raise PhotoboxError(f"nothing was renamed: {error}")


def apply(data, renames, undo):
    def new(photo):
        return renames.get(photo, photo)

    def store():
        data["photos"] = {new(photo): entry for photo, entry in data["photos"].items()}
        data["albums"] = {name: [new(photo) for photo in photos] for name, photos in data["albums"].items()}
        data["covers"] = {name: new(photo) for name, photo in data["covers"].items()}
        data["last_rename"] = undo
        library.save(data)
    move_files(file_moves(renames), store)


def rename(data, text, photos, dry_run):
    renames = plan(data, text, photos)
    if renames and not dry_run:
        apply(data, renames, {new: old for old, new in renames.items()})
    return [f"{old} -> {new}" for old, new in renames.items()]


def undo(data):
    if not data.get("last_rename"):
        raise PhotoboxError("there is no rename to undo")
    renames = {new: old for new, old in data["last_rename"].items() if new in data["photos"]}
    for old in renames.values():
        if old in data["photos"] and old not in renames:
            raise PhotoboxError(f"{old} is in the way")
    apply(data, renames, {})
    return [f"{old} -> {new}" for old, new in sorted(renames.items())]
