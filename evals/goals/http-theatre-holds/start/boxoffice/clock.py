import os
import time
from datetime import datetime, timezone


def now():
    path = os.environ.get("BOXOFFICE_CLOCK")
    if path:
        with open(path) as f:
            return float(f.read())
    return time.time()


def to_text(seconds):
    return datetime.fromtimestamp(int(seconds), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def from_text(text):
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
