import json
import os
import time

TEXTS = {
    "arrived": "Your parcel is in locker {locker}. Code: {code}",
    "first": "Your parcel is waiting in locker {locker}. It is free to collect until today. Code: {code}",
    "final": "Your parcel in locker {locker} goes back after tomorrow. Code: {code}",
}


def queue(store, parcel, kind):
    message = {
        "to": parcel["phone"],
        "kind": kind,
        "parcel": parcel["id"],
        "text": TEXTS[kind].format(**parcel),
    }
    with open(store.outbox, "a", encoding="utf-8") as file:
        file.write(json.dumps(message, ensure_ascii=False) + "\n")


def send(store, parcel, kind):
    queue(store, parcel, kind)
    time.sleep(float(os.environ.get("LOCKERS_GATEWAY_DELAY", "0")))
