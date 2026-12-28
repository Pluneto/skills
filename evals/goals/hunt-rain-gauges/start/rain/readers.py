import json
import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from rain import RainError
from rain.clock import rain_day, read_day, read_moment

INCH = 25.4


@dataclass
class Found:
    """What a file says about its gauge."""
    gauge: str
    place: str
    days: dict = field(default_factory=dict)


def number(text):
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return 0.0


def read_sheet(text):
    lines = [line.strip().split(";") for line in text.splitlines() if line.strip()]
    head = dict(line for line in lines[:2] if len(line) == 2)
    if "gauge" not in head or "place" not in head:
        raise RainError("the first two lines must be gauge and place")
    found = Found(head["gauge"].strip(), head["place"].strip())
    for line in lines[2:]:
        found.days[read_day(line[0]) - timedelta(days=1)] = {"mm": number(line[1])}
    return found


def by_day(hours):
    """Sums and peaks from (moment, amount) of each hour."""
    days = {}
    for moment, amount in hours:
        day = days.setdefault(rain_day(moment), {"mm": 0.0, "peak": 0.0})
        day["mm"] += amount
        day["peak"] = max(day["peak"], amount)
    return days


def read_station(text):
    try:
        data = json.loads(text)
        found = Found(str(data["station"]), data["place"])
        factor = {"mm": 1, "in": INCH}[data.get("unit", "mm")]
        entries = data["counter"]
    except (ValueError, KeyError, TypeError) as error:
        raise RainError(f"is not the file of a station: {error}") from None
    hours, last = [], None
    for moment, value in entries:
        if not isinstance(value, (int, float)):
            continue
        if last is not None:
            if value >= last:
                hours.append((read_moment(moment), (value - last) * factor))
            else:
                hours.append((read_moment(moment), value))
        last = value
    found.days = by_day(hours)
    return found


def read_water(text):
    lines = text.splitlines()
    head = re.fullmatch(r"# gauge (\d+) (.+)", lines[0].strip()) if lines else None
    if not head:
        raise RainError("the first line must be like # gauge 3 Weir")
    hours = []
    try:
        for line in lines[1:]:
            day, time, amount = line.split()
            hours.append((read_moment(f"{day} {time}"), int(amount) / 100))
    except ValueError:
        pass
    return Found(head[1], head[2], by_day(hours))


READERS = {".csv": read_sheet, ".json": read_station, ".txt": read_water}


def read(path):
    path = Path(path)
    if path.suffix.lower() not in READERS:
        raise RainError("is none of the three kinds of files")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise RainError(getattr(error, "strerror", None) or "is not UTF-8") from None
    return READERS[path.suffix.lower()](text)
