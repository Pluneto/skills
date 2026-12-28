import datetime
import os
import re

KINDS = {"bag": "Bag", "clothes": "Clothes", "jewellery": "Jewellery", "keys": "Keys", "phone": "Phone", "towel": "Towel",
         "umbrella": "Umbrella", "other": "Something else"}
KEPT_DAYS = 90


def today():
    fixed = os.environ.get("DESK_TODAY")
    return datetime.date.fromisoformat(fixed) if fixed else datetime.date.today()


def read_day(text):
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", text):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def show_day(text):
    day = datetime.date.fromisoformat(text)
    return f"{day.day} {day:%B %Y}"


def check_item(values):
    errors = {}
    if not 3 <= len(values["what"]) <= 80:
        errors["what"] = "Say what it is, in 3 to 80 characters."
    if values["kind"] not in KINDS:
        errors["kind"] = "Choose a kind."
    day = read_day(values["found"])
    if day is None or day > today():
        errors["found"] = "Give the day it was found, not later than today."
    if not values["where"]:
        errors["where"] = "Say where it was found."
    return errors


def charity_day(item):
    return datetime.date.fromisoformat(item["found"]) + datetime.timedelta(days=KEPT_DAYS)


def why_not_discard(item):
    if item["state"] != "here":
        return "This is not here any more."
    if today() <= charity_day(item):
        return f"This has to be kept until {show_day(charity_day(item).isoformat())}."
    return None
