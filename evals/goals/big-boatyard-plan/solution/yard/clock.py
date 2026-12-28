from datetime import date, datetime, timedelta

FIRST = date(1970, 1, 1)


def at(day, hour=0):
    return (day - FIRST).days * 24 + hour


def day_of(moment):
    return FIRST + timedelta(days=moment // 24)


def as_datetime(moment):
    return datetime(FIRST.year, 1, 1) + timedelta(hours=moment)


def show_day(day):
    return f"{day:%a} {day.day} {day:%b}"


def is_open(work, moment):
    day = day_of(moment)
    return work.opens <= moment % 24 < work.shuts and day.weekday() < 5 and day not in work.closed


def stretches(moments):
    found = []
    for moment in moments:
        if found and found[-1][1] == moment:
            found[-1][1] = moment + 1
        else:
            found.append([moment, moment + 1])
    return found
