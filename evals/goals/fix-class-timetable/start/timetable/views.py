from datetime import timedelta

from .clock import window
from .recur import meetings
from .store import find


def between(data, zone, first_day, last_day):
    begin, end = window(first_day, last_day, zone)
    found = [m for course in data["courses"] for m in meetings(course, begin, end)]
    return sorted(found, key=lambda m: (m.start, m.course["title"]))


def clock(moment, zone):
    return moment.astimezone(zone).strftime("%H:%M")


def agenda(data, zone, day):
    return [f"{clock(m.start, zone)}-{clock(m.end, zone)}  {m.course['title']} ({m.course['room']})"
            for m in between(data, zone, day, day)]


def upcoming(data, zone, course_id, after):
    begin, _ = window(after, after, zone)
    found = meetings(find(data, course_id), begin, begin + timedelta(days=800))
    first = min((m.start for m in found), default=None)
    return first.astimezone(zone).strftime("%Y-%m-%d %H:%M") if first else "none"


def hours(data, zone, course_id, first_day, last_day):
    begin, end = window(first_day, last_day, zone)
    total = sum((m.end - m.start for m in meetings(find(data, course_id), begin, end)), timedelta())
    return f"{total / timedelta(hours=1):g}"


def clashes(data, zone, first_day, last_day):
    rooms = {}
    for m in between(data, zone, first_day, last_day):
        rooms.setdefault((m.start.date(), m.course["room"]), []).append(m)
    pairs = []
    for (_, room), booked in rooms.items():
        for place, one in enumerate(booked):
            for other in booked[place + 1:]:
                if other.start < one.end:
                    pairs.append((one, other, room))
    pairs.sort(key=lambda pair: (pair[0].start, pair[1].start, pair[2]))
    return [f"{one.start.astimezone(zone):%Y-%m-%d} {room}: {one.course['title']} {clock(one.start, zone)}"
            f" / {other.course['title']} {clock(other.start, zone)}" for one, other, room in pairs]
