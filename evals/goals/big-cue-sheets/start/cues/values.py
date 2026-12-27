import re
from decimal import Decimal

NAME = re.compile(r"[a-z][a-z0-9-]*")


def parse_number(text):
    if not re.fullmatch(r"[0-9]{1,3}(\.[0-9])?", text):
        raise ValueError(f"not a cue number: {text}")
    return Decimal(text)


def show_number(number):
    return f"{number.normalize():f}"


def parse_time(text):
    found = re.fullmatch(r"([0-9]+):([0-5][0-9])", text)
    if not found:
        raise ValueError(f"not a time: {text}")
    return int(found[1]) * 60 + int(found[2])


def show_time(seconds):
    return f"{seconds // 60}:{seconds % 60:02d}"


def parse_name(text):
    if not NAME.fullmatch(text) or text == "out":
        raise ValueError(f"not a light: {text}")
    return text


def parse_level(text):
    if not re.fullmatch(r"[0-9]{1,3}", text) or int(text) > 100:
        raise ValueError(f"not a level: {text}")
    return int(text)
