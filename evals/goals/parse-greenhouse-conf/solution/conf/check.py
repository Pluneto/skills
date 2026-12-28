import re

NUMBERS = {"temp_min": (-20, 60), "temp_max": (-20, 60), "light": (0, 100)}


def number(text):
    return float(text) if re.fullmatch(r"-?\d+(\.\d+)?", text) else None


def one(name, value):
    if name in NUMBERS:
        low, high = NUMBERS[name]
        if number(value) is None or not low <= number(value) <= high:
            return f"{name} must be a number from {low} to {high}"
    if name == "fan" and value.lower() not in ("yes", "no"):
        return "fan must be yes or no"
    if name == "water" and not all(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t.strip()) for t in value.split(",")):
        return "water must be times such as 06:00, 18:00"
    return None


def problems(settings):
    found = []
    for key, setting in settings.items():
        section, _, name = key.rpartition(".")
        message = one(name, setting.value)
        if message:
            found.append((setting, message))
        elif name == "temp_min":
            other = settings.get(f"{section}.temp_max" if section else "temp_max")
            if other and number(other.value) is not None and number(other.value) <= number(setting.value):
                found.append((setting, "temp_min must be below temp_max"))
    return found
