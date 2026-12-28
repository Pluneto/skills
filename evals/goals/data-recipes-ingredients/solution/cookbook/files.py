import json
import os
import re
import tempfile
from pathlib import Path

from . import CookbookError

NEWEST = 3


def folder():
    return Path(os.environ.get("COOKBOOK", "recipes"))


def names():
    return sorted(p.stem for p in folder().glob("*.json"))


def file_of(name):
    return folder() / f"{name}.json"


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def load(name):
    try:
        recipe = json.loads(file_of(name).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CookbookError(f"no recipe {name}")
    except ValueError as error:
        raise CookbookError(f"{name}.json is damaged: {error}")
    except OSError as error:
        raise CookbookError(f"cannot read {name}.json: {error.strerror}")
    if not isinstance(recipe, dict) or "title" not in recipe:
        raise CookbookError(f"{name}.json is not a recipe")
    if recipe.get("version", 1) > NEWEST:
        raise CookbookError(f"{name}.json comes from a newer cookbook")
    return recipe


def save(name, recipe):
    target = file_of(name)
    target.parent.mkdir(parents=True, exist_ok=True)
    mode = target.stat().st_mode & 0o777 if target.exists() else 0o644
    handle, temp = tempfile.mkstemp(dir=target.parent, prefix=f".{name}.")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(recipe, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.chmod(temp, mode)
    os.replace(temp, target)
