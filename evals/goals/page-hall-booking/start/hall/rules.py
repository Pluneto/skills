import datetime
import os
import re

ROOMS = {"main": "Main hall", "lounge": "Lounge", "kitchen": "Kitchen"}
CLEANING = {"main": 15}
OPEN, CLOSE = 8 * 60, 23 * 60
FARTHEST = 365


def today():
    fixed = os.environ.get("HALL_TODAY")
    return datetime.date.fromisoformat(fixed) if fixed else datetime.date.today()


def minutes(text):
    hours, mins = text.split(":")
    return int(hours) * 60 + int(mins)


def show_date(text):
    day = datetime.date.fromisoformat(text)
    return f"{day:%a} {day.day} {day:%b %Y}"


def read_date(text):
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", text):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def clash(bookings, room, date, start, end):
    gap = CLEANING.get(room, 0)
    for other in bookings:
        if other["room"] == room and other["date"] == date:
            if minutes(start) < minutes(other["end"]) + gap and minutes(other["start"]) < minutes(end) + gap:
                return other
    return None


def check_time(text):
    if not re.fullmatch(r"([01]\d|2[0-3]):(00|15|30|45)", text):
        return "Give a time on the quarter hour, such as 18:15."
    if not OPEN <= minutes(text) <= CLOSE:
        return "The hall is open from 08:00 to 23:00."
    return None


def check_day(day, closed):
    if day < today():
        return "This day is in the past."
    if day > today() + datetime.timedelta(days=FARTHEST):
        return "This is more than a year ahead."
    if day.isoformat() in closed:
        return "The hall is closed on this day."
    return None


def check(fields, bookings, closed):
    errors = {}
    if fields["room"] not in ROOMS:
        errors["room"] = "Choose a room."
    day = read_date(fields["date"])
    problem = "Give a date." if day is None else check_day(day, closed)
    if problem:
        errors["date"] = problem
    for name in ("start", "end"):
        problem = check_time(fields[name])
        if problem:
            errors[name] = problem
    if "start" not in errors and "end" not in errors and minutes(fields["end"]) <= minutes(fields["start"]):
        errors["end"] = "The end must be after the start."
    if not fields["name"]:
        errors["name"] = "Give a name."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+", fields["email"]):
        errors["email"] = "Give an email address."
    if not errors:
        other = clash(bookings, fields["room"], fields["date"], fields["start"], fields["end"])
        if other:
            errors["start"] = f"{ROOMS[fields['room']]} is taken from {other['start']} to {other['end']}."
    return errors
