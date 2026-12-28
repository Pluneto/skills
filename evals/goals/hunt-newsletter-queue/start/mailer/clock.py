import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

FORM = "%Y-%m-%dT%H:%M:%SZ"


def now():
    path = os.environ.get("MAILER_CLOCK")
    if path:
        return datetime.strptime(Path(path).read_text().strip(), FORM).replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def stamp(moment):
    return moment.strftime(FORM)


def typed(text):
    for form in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(text, form)
        except ValueError:
            continue
    raise ValueError(f"'{text}' is not a time")


def later(minutes):
    return stamp(now() + timedelta(minutes=minutes))
