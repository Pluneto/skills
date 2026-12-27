import re
from datetime import date

from . import files
from .errors import BookError

FIELDS = ("species", "street", "height", "girth", "checked", "felled", "note")
DAYS = ("checked", "felled")
HIGHEST = 600
WIDEST = 1500


def check(name, value):
    if name in ("species", "street"):
        value = (value or "").strip()
        if not value or len(value.splitlines()) > 1:
            raise BookError(f"{name} is one line of text")
    elif name == "note":
        value = (value or "").strip()
    elif value is not None:
        if name == "height" and not 1 <= value <= HIGHEST:
            raise BookError("height is from 0.1 to 60.0 metres")
        if name == "girth" and not 1 <= value <= WIDEST:
            raise BookError("girth is from 1 to 1500 centimetres")
        if name in DAYS and value > files.today():
            raise BookError(f"{name} is in the future")
    return value


def parse_day(text):
    if re.fullmatch(r"\d\d\.\d\d\.\d{4}", text):
        text = f"{text[6:]}-{text[3:5]}-{text[:2]}"
    try:
        if re.fullmatch(r"\d{4}-\d\d-\d\d", text):
            return date.fromisoformat(text).isoformat()
    except ValueError:
        pass
    raise BookError(f"not a day: {text}")


def parse(name, text):
    text = text.strip()
    if name in ("species", "street", "note"):
        return text
    if not text:
        return None
    if name in DAYS:
        return parse_day(text)
    if name == "height":
        if not re.fullmatch(r"\d+([.,]\d)?", text):
            raise BookError(f"not a height: {text}")
        whole, _, part = text.replace(",", ".").partition(".")
        return int(whole) * 10 + int(part or 0)
    if not re.fullmatch(r"\d+", text):
        raise BookError(f"not a girth: {text}")
    return int(text)


def show(name, value):
    if value is None:
        return ""
    if name == "height":
        return f"{value // 10}.{value % 10}"
    return str(value)


def for_book(name, value):
    if name in DAYS and value:
        return f"{value[8:]}.{value[5:7]}.{value[:4]}"
    return show(name, value).replace(".", ",") if name == "height" else show(name, value)
