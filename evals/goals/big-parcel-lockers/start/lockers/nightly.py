from .fees import FREE_DAYS, LAST_DAY, days_of
from .messages import send
from .parcels import state_of


def reminder_for(parcel):
    days = days_of(parcel)
    sent = parcel.get("reminders") or []
    if days >= LAST_DAY - 1:
        return None if "final" in sent else "final"
    if days >= FREE_DAYS and not sent:
        return "first"
    return None


def run(store):
    reminded = expired = 0
    for parcel in store.parcels:
        if state_of(parcel) != "waiting":
            continue
        if days_of(parcel) > LAST_DAY:
            parcel["state"] = "expired"
            expired += 1
            continue
        kind = reminder_for(parcel)
        if kind:
            send(store, parcel, kind)
            parcel["reminders"] = [*(parcel.get("reminders") or []), kind]
            reminded += 1
    store.save()
    return reminded, expired
