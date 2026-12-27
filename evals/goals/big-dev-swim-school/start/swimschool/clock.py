import os
import re
import time
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

SCHOOL = ZoneInfo("Europe/Amsterdam")


def now():
    path = os.environ.get("SWIMSCHOOL_CLOCK")
    if path:
        with open(path) as f:
            return int(float(f.read()))
    return int(time.time())


def moment_text(moment):
    return datetime.fromtimestamp(moment, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_day(text):
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    try:
        return 2000 <= date.fromisoformat(text).year < 2100
    except ValueError:
        return False


def is_time(text):
    return isinstance(text, str) and bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", text))


def at_school(day, time_of_day):
    return int(datetime.fromisoformat(f"{day}T{time_of_day}").replace(tzinfo=SCHOOL).timestamp())
