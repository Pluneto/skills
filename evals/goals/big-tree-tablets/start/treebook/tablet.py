import json

from . import files
from .errors import BookError


def file_name(number):
    return f"tree-{number:04d}.json"


def for_tablet(tree):
    return {"species": tree["species"], "street": tree["street"],
            "height_cm": None if tree["height"] is None else tree["height"] * 10, "girth_cm": tree["girth"],
            "checked": tree["checked"], "felled": tree["felled"], "note": tree["note"]}


def write_json(path, data):
    files.replace(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def pack(book, folder, name, streets):
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise BookError(f"{folder} is not empty")
    wanted = {street.casefold() for street in streets}
    packed = {}
    for number, tree in sorted(book.trees.items()):
        if tree["street"].casefold() in wanted and not tree["felled"]:
            packed[str(number)] = for_tablet(tree)
            write_json(folder / file_name(number), {"id": number, **packed[str(number)]})
    write_json(folder / "packed.json", {"tablet": name, "streets": streets, "trees": packed})
    return len(packed)
