import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo

BILLING_ZONE = ZoneInfo("Europe/Amsterdam")


def now():
    path = os.environ.get("POSTCODES_CLOCK")
    if path:
        with open(path) as f:
            return float(f.read())
    return time.time()


def billing_day(moment):
    return datetime.fromtimestamp(moment, BILLING_ZONE).date().isoformat()
