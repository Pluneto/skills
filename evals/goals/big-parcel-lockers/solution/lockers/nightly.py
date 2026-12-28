from .fees import FREE_DAYS, days_of, last_day_number
from .messages import queue, wait_for_gateway
from .parcels import state_of


def reminder_for(store, parcel):
    days = days_of(store, parcel)
    sent = parcel.get("reminders") or (["first"] if parcel.get("reminded") else [])
    if days >= last_day_number(parcel) - 1:
        return None if "final" in sent else "final"
    if days >= FREE_DAYS and not sent:
        return "first"
    return None


def expire(store):
    late = [p for p in store.parcels if p.get("state", "waiting") == "waiting" and state_of(store, p) == "expired"]
    for parcel in late:
        parcel["state"] = "expired"
    store.save()
    return len(late)


def remind(store, ident):
    parcel = next((p for p in store.parcels if p["id"] == ident), None)
    if parcel is None or state_of(store, parcel) != "waiting":
        return False
    kind = reminder_for(store, parcel)
    if kind is None:
        return False
    parcel["reminders"] = [*(parcel.get("reminders") or []), kind]
    store.save()
    queue(store, parcel, kind)
    return True


def run(store):
    with store.changing() as current:
        expired = expire(current)
        waiting = [p["id"] for p in current.parcels if state_of(current, p) == "waiting"]
    reminded = 0
    for ident in waiting:
        with store.changing() as current:
            sent = remind(current, ident)
        if sent:
            reminded += 1
            wait_for_gateway()
    return reminded, expired
