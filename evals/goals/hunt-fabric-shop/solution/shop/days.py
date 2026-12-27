import os
from datetime import date, timedelta
from pathlib import Path

KEEP = 14


def today():
    path = os.environ.get("SHOP_TODAY")
    return Path(path).read_text().strip() if path else date.today().isoformat()


def checked(text):
    return date.fromisoformat(text).isoformat()


def first_day():
    return (date.fromisoformat(today()) - timedelta(days=KEEP)).isoformat()


def days_left(day):
    return (date.fromisoformat(until(day)) - date.fromisoformat(today())).days


def until(day):
    return (date.fromisoformat(day) + timedelta(days=KEEP)).isoformat()
