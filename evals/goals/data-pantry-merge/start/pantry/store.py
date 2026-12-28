import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

VERSION = 1


class PantryError(Exception):
    pass


def path():
    return Path(os.environ.get("PANTRY", "pantry.json"))


def now():
    fixed = os.environ.get("PANTRY_NOW")
    return fixed or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def read(file):
    try:
        data = json.loads(Path(file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise PantryError(f"cannot read {file}: {error}")
    if not isinstance(data, dict) or not isinstance(data.get("items"), dict):
        raise PantryError(f"{file} is not a pantry")
    if data.get("version", 1) > VERSION:
        raise PantryError(f"{file} is from a newer pantry")
    return data


def load():
    return read(path()) if path().exists() else {"version": VERSION, "items": {}}


def save(data):
    data["updated"] = now()
    target = path()
    handle, temp = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.chmod(temp, target.stat().st_mode & 0o777 if target.exists() else 0o644)
    os.replace(temp, target)
