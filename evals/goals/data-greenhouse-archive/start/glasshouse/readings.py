import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class Reading:
    at: datetime
    value: float


def parse_time(text):
    at = datetime.fromisoformat(text)
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    return at.astimezone(timezone.utc)


def parse(line):
    try:
        text = line.decode("utf-8")
        if text.startswith("{"):
            data = json.loads(text)
            at, value = data["at"], float(data["value"])
        else:
            at, value = text.split(";")
            value = float(value)
        if not math.isfinite(value):
            return None
        return Reading(parse_time(at.strip()), value)
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return None


def make_line(at, value):
    return json.dumps({"at": at, "value": value}).encode() + b"\n"


def current(lines):
    latest = {}
    for line in lines:
        reading = parse(line)
        if reading:
            latest[reading.at] = reading
    return [latest[at] for at in sorted(latest)]
