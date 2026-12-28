import os
import time
from datetime import datetime, timezone


def now():
    path = os.environ.get("GIFTCARDS_CLOCK")
    if path:
        with open(path) as f:
            return float(f.read())
    return time.time()


def day_of(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%d")
