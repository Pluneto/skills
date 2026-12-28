import os
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

FORM = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    return datetime.strptime(text, FORM).replace(tzinfo=timezone.utc)


def now():
    path = os.environ.get("MAILER_CLOCK")
    return parse(Path(path).read_text().strip()) if path else datetime.now(timezone.utc)


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime(FORM)


def typed(text, zone):
    for form in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(text, form).replace(tzinfo=zone)
        except ValueError:
            continue
    raise ValueError(f"'{text}' is not a time")


def day_bounds(day, zone):
    return tuple(stamp(datetime.combine(day + timedelta(days=more), time(), zone)) for more in (0, 1))


def later(minutes):
    return stamp(now() + timedelta(minutes=minutes))
