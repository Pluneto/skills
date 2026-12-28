import json
import os
import tempfile
from datetime import date
from pathlib import Path

from .errors import ShopError


def folder():
    return Path(os.environ.get("SHOPTIME", "shop"))


def today():
    return date.fromisoformat(os.environ["SHOPTIME_TODAY"]) if os.environ.get("SHOPTIME_TODAY") else date.today()


def replace(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
        out.write(text)
    os.chmod(temp, path.stat().st_mode & 0o777 if path.exists() else 0o644)
    os.replace(temp, path)


def read_json(name, default):
    path = folder() / name
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ShopError(f"{path} is damaged: {error}")


def write_json(name, data):
    replace(folder() / name, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def add_to_journal(command):
    folder().mkdir(parents=True, exist_ok=True)
    with open(folder() / "journal.txt", "a", encoding="utf-8") as out:
        out.write(f"{today().isoformat()}  {command}\n")
