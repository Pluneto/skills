import json
from pathlib import Path

from .days import today


def path(folder, year):
    return Path(folder) / "cache" / f"{year}.json"


def load(folder, year):
    if path(folder, year).exists():
        return json.loads(path(folder, year).read_text())
    return None


def save(folder, year, numbers):
    if year < today().year:
        path(folder, year).parent.mkdir(exist_ok=True)
        path(folder, year).write_text(json.dumps(numbers))
