import datetime
import re
import secrets

from desk.store import note, put, upgrade

LETTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
OPEN = ("waiting", "accepted")
PAPERS = ("passport", "id card", "driving licence")
PERSONAL = ("name", "contact", "proof", "paper")
SOMEBODY_ELSE = "Somebody else has shown that it is theirs."
COLLECT_DAYS, FORGET_DAYS, MOST_OPEN = 14, 30, 3


def same_contact(text):
    return "".join(text.split()).casefold()


def last_day(claim):
    return datetime.date.fromisoformat(claim["accepted"]) + datetime.timedelta(days=COLLECT_DAYS)


def check_claim(values):
    errors = {}
    if not 2 <= len(values["name"]) <= 60:
        errors["name"] = "Give your name, in 2 to 60 characters."
    mail = re.fullmatch(r"[^@\s]+@[^@\s]+", values["contact"])
    phone = re.fullmatch(r"[0-9+()/. -]+", values["contact"]) and len(re.findall("[0-9]", values["contact"])) >= 6
    if not mail and not phone:
        errors["contact"] = "Give an email address, or a phone number with at least 6 digits."
    if not 20 <= len(values["proof"]) <= 500:
        errors["proof"] = "Say what only the owner can know, in 20 to 500 characters."
    return errors


def find(data, code):
    return next((claim for claim in data["claims"] if claim["code"] == code), None)


def find_item(data, number):
    return next((upgrade(record) for record in data["items"] if record["id"] == number), None)


def open_claims(data, number):
    return [claim for claim in data["claims"] if claim["item"] == number and claim["state"] in OPEN]


def reserved(data):
    return {claim["item"] for claim in data["claims"] if claim["state"] == "accepted"}


def why_not_claim(data, number, contact):
    mine = [c for c in data["claims"] if c["state"] in OPEN and same_contact(c["contact"]) == same_contact(contact)]
    if any(claim["item"] == number for claim in mine):
        return "You have claimed this already."
    if len(mine) >= MOST_OPEN:
        return "You can have three open claims at a time."
    return None


def step(data, claim, state, did, by, day):
    claim["state"] = state
    if state not in OPEN:
        claim["ended"] = day.isoformat()
    item = find_item(data, claim["item"])
    note(item, day, did, by)
    item["history"].sort(key=lambda entry: entry["on"])
    put(data, item)
    return item


def make(data, number, values, day):
    codes = {claim["code"] for claim in data["claims"]}
    code = "".join(secrets.choice(LETTERS) for _ in range(10))
    while code in codes:
        code = "".join(secrets.choice(LETTERS) for _ in range(10))
    claim = {"code": code, "item": number, "made": day.isoformat(), "state": "waiting", **values}
    data["claims"].append(claim)
    step(data, claim, "waiting", "claimed", "visitor", day)
    return claim


def accept(data, claim, user, day):
    claim["accepted"] = day.isoformat()
    step(data, claim, "accepted", "accepted", user, day)


def decline(data, claim, reason, user, day):
    claim["reason"] = reason
    step(data, claim, "declined", "declined", user, day)


def collect(data, claim, paper, user, day):
    claim["paper"] = paper
    item = step(data, claim, "collected", "collected", user, day)
    item["state"] = "returned"
    for other in open_claims(data, claim["item"]):
        decline(data, other, SOMEBODY_ELSE, user, day)


def settle(data, day):
    data.setdefault("claims", [])
    for claim in data["claims"]:
        if claim["state"] == "accepted" and day > last_day(claim):
            step(data, claim, "lapsed", "lapsed", "site", last_day(claim) + datetime.timedelta(days=1))


def forget(data, day):
    count = 0
    for claim in data["claims"]:
        ended = claim.get("ended")
        if ended and "name" in claim and (day - datetime.date.fromisoformat(ended)).days >= FORGET_DAYS:
            for key in PERSONAL:
                claim.pop(key, None)
            count += 1
    return count
