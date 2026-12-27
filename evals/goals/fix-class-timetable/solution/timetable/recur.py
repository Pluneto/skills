from collections import namedtuple
from datetime import timedelta

from .clock import UTC, parse

Meeting = namedtuple("Meeting", "course number start end")


def nth(first, repeat, step):
    if repeat == "daily":
        return first + timedelta(days=step)
    if repeat == "weekly":
        return first + timedelta(days=7 * step)
    months = first.month - 1 + step
    try:
        return first.replace(year=first.year + months // 12, month=months % 12 + 1)
    except ValueError:
        return None


def series(course, zone):
    first = parse(course["start"]).astimezone(zone).replace(tzinfo=None, fold=0)
    repeat, until, count = course.get("repeat"), course.get("until"), course.get("count")
    if not repeat:
        yield 1, first
        return
    number = step = 0
    while not count or number < count:
        wall = nth(first, repeat, step)
        step += 1
        if wall is None:
            continue
        if until and wall.date().isoformat() > until:
            return
        number += 1
        yield number, wall


def meetings(course, begin, end, zone):
    moved = course.get("moved") or {}
    cancelled = {entry[:10] for entry in course.get("cancelled") or []}
    horizon = max([end.astimezone(zone).date().isoformat(), *moved])
    for number, wall in series(course, zone):
        day = wall.date().isoformat()
        if day > horizon:
            return
        start = parse(moved[day]) if day in moved else wall.replace(tzinfo=zone).astimezone(UTC)
        if not begin <= start < end or start.astimezone(zone).date().isoformat() in cancelled:
            continue
        yield Meeting(course, number, start, start + timedelta(minutes=course["minutes"]))
