from .clock import from_local, stamp
from .store import find


def add(data, zone, args):
    if any(course["id"] == args.id for course in data["courses"]):
        raise ValueError(f"course '{args.id}' already exists")
    data["courses"].append({
        "id": args.id,
        "title": args.title,
        "room": args.room,
        "start": stamp(from_local(args.date, args.time, zone)),
        "minutes": args.minutes,
        "repeat": args.repeat,
        "until": args.until,
        "count": args.count,
        "cancelled": [],
        "moved": {},
    })


def cancel(data, course_id, day):
    course = find(data, course_id)
    cancelled = course.get("cancelled") or []
    if not any(entry.startswith(day) for entry in cancelled):
        cancelled.append(day + course["start"][10:])
    course["cancelled"] = cancelled


def restore(data, course_id, day):
    course = find(data, course_id)
    course["cancelled"] = [entry for entry in course.get("cancelled") or [] if not entry.startswith(day)]


def move(data, zone, course_id, day, new_day, clock):
    course = find(data, course_id)
    course["moved"] = {**(course.get("moved") or {}), day: stamp(from_local(new_day, clock, zone))}
