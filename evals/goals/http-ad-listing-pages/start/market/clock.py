import os
import time


def now():
    path = os.environ.get("MARKET_CLOCK")
    if path:
        with open(path) as f:
            return int(float(f.read()))
    return int(time.time())
