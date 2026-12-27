import json
import math
import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from rain import RainError
from rain.clock import HOUR, rain_day, read_day, read_moment

INCH = 25.4
SOURCES = {".csv": "sheet", ".json": "station", ".txt": "water"}


@dataclass
class Found:
    """What a file says about its gauge."""
    gauge: str
    place: str
    days: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)


def number(text):
    value = float(text.strip().replace(",", "."))
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{text.strip()} is no amount of rain")
    return value


def read_sheet(text):
    lines = [(count, line) for count, line in enumerate(text.splitlines(), 1) if line.strip()]
    head = dict(line.split(";", 1) for _, line in lines[:2] if ";" in line)
    if "gauge" not in head or "place" not in head:
        raise RainError("the first two lines must be gauge and place")
    found = Found(head["gauge"].strip(), head["place"].strip())
    for count, line in lines[2:]:
        try:
            day, amount = line.split(";")
            day = read_day(day.strip()) - timedelta(days=1)
            if amount.strip() != "-":
                found.days[day] = {"mm": round(number(amount), 3)}
        except ValueError:
            found.problems.append((count, f"can't read \"{line}\""))
    return found


def by_day(hours):
    """Sums and peaks of the days of which all hours are there, from {end of the hour: amount}."""
    days = {}
    for end, amount in hours.items():
        days.setdefault(rain_day(end), []).append((round(amount, 3), -end.timestamp(), end))
    found = {}
    for day, amounts in days.items():
        if len(amounts) == 24:
            peak, _, end = max(amounts)
            found[day] = {"mm": round(sum(amount for amount, *_ in amounts), 3), "peak": peak, "hour": f"{end - HOUR:%H}-{end:%H}"}
    return found


def read_station(text):
    try:
        data = json.loads(text)
        found = Found(str(data["station"]), data["place"])
        factor = {"mm": 1, "in": INCH}[data.get("unit", "mm")]
        entries = list(data["counter"])
    except (ValueError, KeyError, TypeError) as error:
        raise RainError(f"is not the file of a station: {error}") from None
    hours, before = {}, None
    for count, entry in enumerate(entries, 1):
        try:
            moment, value = entry
            moment = read_moment(moment)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(value)
        except (TypeError, ValueError):
            found.problems.append((count, f"can't read {json.dumps(entry)}"))
            continue
        if before and moment - before[0] == HOUR:
            hours[moment] = (value - before[1] if value >= before[1] else value) * factor
        before = moment, value
    found.days = by_day(hours)
    return found


def read_water(text):
    lines = text.splitlines()
    head = re.fullmatch(r"# gauge (\d+) (.+)", lines[0].strip()) if lines else None
    if not head:
        raise RainError("the first line must be like # gauge 3 Weir")
    found, hours = Found(head[1], head[2]), {}
    for count, line in enumerate(lines[1:], 2):
        if not line.strip():
            continue
        try:
            day, time, amount = line.split()
            if not amount.isdecimal():
                raise ValueError(amount)
            hours[read_moment(f"{day} {time}")] = int(amount) / 100
        except ValueError:
            found.problems.append((count, f"can't read \"{line}\""))
    found.days = by_day(hours)
    return found


READERS = {"sheet": read_sheet, "station": read_station, "water": read_water}


def read(path):
    path = Path(path)
    source = SOURCES.get(path.suffix.lower())
    if not source:
        raise RainError("is none of the three kinds of files")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise RainError(getattr(error, "strerror", None) or "is not UTF-8") from None
    found = READERS[source](text)
    found.gauge = f"{source}:{found.gauge}"
    return found
