import os
from datetime import datetime, timezone
from pathlib import Path


def now():
    path = os.environ.get("LOCKERS_CLOCK")
    if path:
        return parse(Path(path).read_text().strip())
    return datetime.now(timezone.utc)


def parse(text):
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")
