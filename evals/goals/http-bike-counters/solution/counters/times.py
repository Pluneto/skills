import os
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def now():
    path = os.environ.get("COUNTERS_CLOCK")
    if path:
        with open(path) as f:
            return float(f.read())
    return time.time()


def from_text(text):
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def local_hour(moment, zone):
    local = datetime.fromtimestamp(moment, ZoneInfo(zone))
    return local.date().isoformat(), local.hour


def start_of_hour(day, hour, zone):
    local = datetime.combine(datetime.fromisoformat(day), datetime.min.time(), ZoneInfo(zone)).replace(hour=hour)
    return local.timestamp()
