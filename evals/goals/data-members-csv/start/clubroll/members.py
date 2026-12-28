import re
from datetime import date, datetime

from .store import ClubError

COLUMNS = ["no", "name", "email", "phone", "born", "joined", "left", "newsletter"]
DAYS = ("born", "joined", "left")
NEWSLETTER = ("yes", "no", "refused")


def value(member, column):
    if column == "newsletter":
        return member.get("newsletter") or "no"
    return member.get(column) or ""


def clean(column, text):
    text = text.strip()
    if column == "name" and not text:
        raise ClubError("a member needs a name")
    if column == "email" and text and not re.fullmatch(r"[^@\s]+@[^@\s]+", text):
        raise ClubError(f"not an email address: {text}")
    if column == "newsletter" and text not in NEWSLETTER:
        raise ClubError(f"newsletter is yes, no or refused, not {text}")
    if column in DAYS:
        return clean_day(text)
    return text


def clean_day(text):
    if not text:
        return None
    for pattern, form in ((r"\d{4}-\d\d-\d\d", "%Y-%m-%d"), (r"\d\d?\.\d\d?\.\d{4}", "%d.%m.%Y")):
        if re.fullmatch(pattern, text):
            try:
                return datetime.strptime(text, form).date().isoformat()
            except ValueError:
                break
    raise ClubError(f"not a day: {text}")


def get(data, number):
    for member in data["members"]:
        if member["no"] == number:
            return member
    raise ClubError(f"no member {number}")


def by_email(data, email):
    for member in data["members"]:
        if email and value(member, "email").lower() == email.lower():
            return member
    return None


def add(data, name, email="", phone="", born=""):
    member = {"no": data["next_no"], "name": clean("name", name), "email": clean("email", email),
              "phone": clean("phone", phone), "born": clean("born", born), "joined": date.today().isoformat(),
              "left": None, "newsletter": "no"}
    if by_email(data, member["email"]):
        raise ClubError(f"{member['email']} is taken")
    data["members"].append(member)
    data["next_no"] += 1
    return member


def leave(data, number):
    get(data, number)["left"] = date.today().isoformat()


def set_newsletter(data, number, choice):
    get(data, number)["newsletter"] = choice
