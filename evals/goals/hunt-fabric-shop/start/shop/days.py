import os
from datetime import date, timedelta
from pathlib import Path

KEEP = 14


def today():
    path = os.environ.get("SHOP_TODAY")
    return Path(path).read_text().strip() if path else date.today().isoformat()


def checked(text):
    return date.fromisoformat(text).isoformat()


def until(day):
    return (date.fromisoformat(day) + timedelta(days=KEEP)).isoformat()
