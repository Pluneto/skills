import json
import os
import time

from .codes import six_digits

TEXTS = {
    "arrived": "Your parcel is in locker {locker}. Code: {code}",
    "first": "Your parcel is waiting in locker {locker}. It is free to collect until today. Code: {code}",
    "code": "New code for locker {locker}: {code}",
    "final": "Your parcel in locker {locker} goes back after tomorrow. Code: {code}",
}


def queue(store, parcel, kind):
    message = {
        "to": parcel["phone"],
        "kind": kind,
        "parcel": parcel["id"],
        "text": TEXTS[kind].format(**{**parcel, "code": six_digits(parcel["code"])}),
    }
    with open(store.outbox, "a", encoding="utf-8") as file:
        file.write(json.dumps(message, ensure_ascii=False) + "\n")


def wait_for_gateway():
    time.sleep(float(os.environ.get("LOCKERS_GATEWAY_DELAY", "0")))
