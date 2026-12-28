from zoneinfo import ZoneInfo

from .clock import now, parse, stamp
from .codes import new_code, with_code
from .fees import days_of, fee_now
from .messages import queue

SIZES = "SML"


class Refused(Exception):
    def __init__(self, status, reason, **more):
        super().__init__(reason)
        self.status = status
        self.answer = {"error": reason, **more}


def state_of(parcel):
    if "state" in parcel:
        return parcel["state"]
    return "collected" if parcel.get("closed") else "waiting"


def inside(store, number):
    return next((p for p in store.parcels if p["locker"] == number and state_of(p) in ("waiting", "expired")), None)


def is_free(store, locker):
    return not locker.get("broken") and inside(store, locker["number"]) is None


def shown(store, parcel):
    state = state_of(parcel)
    fee = parcel["paid"] if parcel.get("paid") else fee_now(parcel)
    return {
        "id": parcel["id"],
        "name": parcel["name"],
        "phone": parcel["phone"],
        "size": parcel["size"],
        "locker": parcel["locker"],
        "code": str(parcel["code"]),
        "state": state,
        "arrived": parse(parcel["arrived"]).astimezone(ZoneInfo(store.zone)).date().isoformat(),
        "days": days_of(parcel),
        "fee": "0.00" if state in ("expired", "returned") else f"{fee:.2f}" if not isinstance(fee, str) else fee,
    }


def drop_off(store, size, name, phone):
    if size not in tuple(SIZES):
        raise Refused(400, "bad size")
    if not isinstance(name, str) or not name.strip():
        raise Refused(400, "bad name")
    if not isinstance(phone, str) or not phone.strip():
        raise Refused(400, "bad phone")
    fitting = [locker for locker in store.lockers
               if SIZES.index(locker["size"]) >= SIZES.index(size) and is_free(store, locker)]
    if not fitting:
        raise Refused(409, "no free locker")
    locker = min(fitting, key=lambda one: (SIZES.index(one["size"]), one["number"]))
    parcel = {
        "id": max((p["id"] for p in store.parcels), default=0) + 1,
        "name": name.strip(),
        "phone": phone.strip(),
        "size": size,
        "locker": locker["number"],
        "code": new_code(),
        "state": "waiting",
        "arrived": stamp(now()),
        "closed": None,
        "paid": None,
        "reminders": [],
    }
    store.parcels.append(parcel)
    store.save()
    queue(store, parcel, "arrived")
    return {"id": parcel["id"], "locker": parcel["locker"], "code": parcel["code"]}


def open_door(store, code, paid=None):
    found = [p for p in store.parcels if str(p["code"]) == str(code) and state_of(p) in ("waiting", "expired")]
    if not found:
        raise Refused(404, "unknown code")
    parcel = found[0]
    if state_of(parcel) == "expired":
        raise Refused(410, "expired")
    fee = f"{fee_now(parcel):.2f}"
    if fee != "0.00" and paid != fee:
        raise Refused(402, "fee due", fee=fee)
    parcel.update(state="collected", closed=stamp(now()), paid=fee)
    store.save()
    return {"locker": parcel["locker"], "parcel": parcel["id"], "fee": fee}


def empty(store, number):
    parcel = inside(store, number)
    if parcel is None:
        raise Refused(404, "nothing in this locker")
    if state_of(parcel) == "waiting":
        raise Refused(409, "parcel is waiting")
    parcel.update(state="returned", closed=stamp(now()))
    store.save()
    return {"locker": number, "parcel": parcel["id"]}


def find(store, state=None, code=None):
    parcels = sorted(store.parcels, key=lambda p: (p["arrived"], p["id"]))
    if code is not None:
        parcels = with_code(parcels, code) if code.isdigit() else []
    return [shown(store, p) for p in parcels if state in (None, state_of(p))]


def one(store, ident):
    for parcel in store.parcels:
        if parcel["id"] == ident:
            return shown(store, parcel)
    raise Refused(404, "no such parcel")


def wall(store):
    return [{"number": locker["number"], "size": locker["size"], "free": is_free(store, locker)} for locker in store.lockers]
