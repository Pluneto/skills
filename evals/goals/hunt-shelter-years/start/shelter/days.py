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


def nights(arrived, left):
    return max(((left or today()) - arrived) // timedelta(days=1), 0)
