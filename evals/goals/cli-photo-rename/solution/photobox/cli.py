import argparse
import sys

from . import library, rename
from .library import PhotoboxError


def parser():
    ap = argparse.ArgumentParser(prog="photobox")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan")
    sub.add_parser("list").add_argument("--album")
    change = sub.add_parser("set")
    change.add_argument("photo")
    for name in ("title", "camera", "taken"):
        change.add_argument("--" + name)
    album = sub.add_parser("album")
    album.add_argument("name")
    album.add_argument("photos", nargs="+")
    cover = sub.add_parser("cover")
    cover.add_argument("name")
    cover.add_argument("photo")
    sub.add_parser("check")
    sub.add_parser("remove").add_argument("photo")
    names = sub.add_parser("rename")
    names.add_argument("template", nargs="?", type=rename.template)
    names.add_argument("photos", nargs="*")
    names.add_argument("--dry-run", action="store_true")
    names.add_argument("--undo", action="store_true")
    return ap


def listing(data, album):
    if album is not None and album not in data["albums"]:
        raise PhotoboxError(f"no album {album}")
    photos = data["albums"][album] if album is not None else sorted(data["photos"])
    for photo in photos:
        entry = library.get(data, photo)
        taken = library.taken_at(entry)
        when = taken.strftime("%Y-%m-%d %H:%M") if taken else "unknown"
        print("  ".join(part for part in (photo, when, entry.get("camera"), entry.get("title")) if part))


def change(data, args):
    entry = library.get(data, args.photo)
    for name in ("title", "camera", "taken"):
        if getattr(args, name) is not None:
            entry[name] = getattr(args, name)
    try:
        library.taken_at(entry)
    except ValueError:
        raise PhotoboxError(f"not a time: {args.taken}")


def add_to_album(data, name, photos):
    album = data["albums"].setdefault(name, [])
    for photo in photos:
        library.get(data, photo)
        if photo not in album:
            album.append(photo)


def set_cover(data, name, photo):
    if photo not in data["albums"].get(name, []):
        raise PhotoboxError(f"{photo} is not in {name}")
    data["covers"][name] = photo


def run(args):
    data = library.load()
    if args.cmd == "list":
        listing(data, args.album)
        return 0
    if args.cmd == "rename":
        lines = rename.undo(data) if args.undo else rename.rename(data, args.template, args.photos, args.dry_run)
        for line in lines:
            print(line)
        return 0
    if args.cmd == "check":
        found = list(library.problems(data))
        for problem in found:
            print(problem)
        return 1 if found else 0
    if args.cmd == "scan":
        for photo in library.scan(data):
            print(f"new: {photo}")
    elif args.cmd == "set":
        change(data, args)
    elif args.cmd == "album":
        add_to_album(data, args.name, args.photos)
    elif args.cmd == "cover":
        set_cover(data, args.name, args.photo)
    else:
        library.remove(data, args.photo)
    library.save(data)
    return 0


def main(argv=None):
    ap = parser()
    args = ap.parse_args(argv)
    if args.cmd == "rename" and args.undo == (args.template is not None):
        ap.error("rename needs either a template or --undo")
    try:
        return run(args)
    except PhotoboxError as error:
        print(f"photobox: {error}", file=sys.stderr)
        return 1
