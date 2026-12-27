import os
import time
from datetime import datetime, timedelta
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


def next_billing_day(moment):
    tomorrow = datetime.fromtimestamp(moment, BILLING_ZONE).date() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=BILLING_ZONE).timestamp()
