import os
from datetime import date, datetime, timedelta


def today():
    text = os.environ.get("SHELTER_TODAY")
    return date.fromisoformat(text) if text else date.today()


def read_day(text):
    text = text.strip()
    if "." in text:
        return datetime.strptime(text, "%d.%m.%Y").date()
    return date.fromisoformat(text)


def last_day(year):
    return min(date(year, 12, 31), today())


def of_year(year):
    return date(year, 1, 1), date(year, 12, 31)


def nights(arrived, left, period=(date.min, date.max)):
    first, last = max(arrived, period[0]), min(left or date.max, today(), last_plus_one(period[1]))
    return max((last - first).days, 0)


def last_plus_one(day):
    return day if day == date.max else day + timedelta(days=1)
