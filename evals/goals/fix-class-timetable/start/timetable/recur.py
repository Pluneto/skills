from collections import namedtuple
from datetime import timedelta

from .clock import parse, stamp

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


def series(course):
    first = parse(course["start"])
    repeat, until, count = course.get("repeat"), course.get("until"), course.get("count")
    if not repeat:
        yield 1, first
        return
    number = step = 0
    while not count or number < count:
        moment = nth(first, repeat, step)
        step += 1
        if moment is None:
            continue
        if until and moment.date().isoformat() > until:
            return
        number += 1
        yield number, moment


def meetings(course, begin, end):
    moved = course.get("moved") or {}
    cancelled = set(course.get("cancelled") or [])
    horizon = max([stamp(end), *(day + "T99" for day in moved)])
    for number, moment in series(course):
        if stamp(moment) > horizon:
            return
        day = moment.date().isoformat()
        if day in moved:
            moment = parse(moved[day])
        if stamp(moment) in cancelled or not begin <= moment < end:
            continue
        yield Meeting(course, number, moment, moment + timedelta(minutes=course["minutes"]))
