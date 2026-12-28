import os
import time


def now():
    path = os.environ.get("FORMS_CLOCK")
    if path:
        with open(path) as f:
            return float(f.read())
    return time.time()
