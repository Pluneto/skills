import re

TOWNS = {
    "1011AB": "Amsterdam",
    "1012AB": "Amsterdam",
    "2011AA": "Haarlem",
    "2511AA": "Den Haag",
    "3011AA": "Rotterdam",
    "3511AA": "Utrecht",
    "5611AA": "Eindhoven",
    "6211AA": "Maastricht",
    "8011AA": "Zwolle",
    "9711AA": "Groningen",
}


def normal(text):
    if not isinstance(text, str):
        return None
    text = text.replace(" ", "").upper()
    return text if re.fullmatch(r"[1-9][0-9]{3}[A-Z]{2}", text) else None


def town(postcode):
    return TOWNS.get(postcode)
