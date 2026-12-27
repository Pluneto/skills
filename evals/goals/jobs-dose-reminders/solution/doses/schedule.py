import calendar
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)


def checked_zone(name):
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, OSError) as error:
        raise ValueError(name) from error
    return name


def checked_every(text):
    month = re.fullmatch(r"month:([0-9]{1,2})", text)
    if month and 1 <= int(month[1]) <= 31:
        return text
    if text == "day" or all(day in WEEKDAYS for day in text.split(",")):
        return text
    raise ValueError(text)


def falls_on(every, date):
    if every == "day":
        return True
    if every.startswith("month:"):
        return date.day == min(int(every[6:]), calendar.monthrange(date.year, date.month)[1])
    return WEEKDAYS[date.weekday()] in every.split(",")


def moment_of(date, clock, zone):
    wall = datetime.combine(date, datetime.strptime(clock, "%H:%M").time())
    while True:
        moment = wall.replace(tzinfo=zone).astimezone(timezone.utc)
        if moment.astimezone(zone).replace(tzinfo=None) == wall:
            return moment
        wall += MINUTE


def last_due(reminder, zone, since, now):
    date = now.astimezone(zone).date() + DAY
    first = max(since.astimezone(zone).date(), date - 3 * DAY) - DAY
    while date >= first:
        if falls_on(reminder["every"], date) and date.isoformat() not in reminder["sent_dates"]:
            moment = moment_of(date, reminder["clock"], zone)
            if since < moment <= now:
                return date, moment
        date -= DAY
    return None


def coming(reminder, zone, after):
    date = after.astimezone(zone).date() - DAY
    while True:
        if falls_on(reminder["every"], date) and date.isoformat() not in reminder["sent_dates"]:
            moment = moment_of(date, reminder["clock"], zone)
            if moment > after:
                yield moment.astimezone(zone)
        date += DAY
