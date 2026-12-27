from .clock import now, stamp
from .codes import new_code, six_digits, typed_code, with_code
from .fees import arrival_day, days_of, fee_of, last_day, last_day_number
from .messages import queue

SIZES = "SML"


class Refused(Exception):
    def __init__(self, status, reason, **more):
        super().__init__(reason)
        self.status = status
        self.answer = {"error": reason, **more}


def state_of(store, parcel):
    state = parcel.get("state") or ("collected" if parcel.get("closed") else "waiting")
    if state == "waiting" and days_of(store, parcel) > last_day_number(parcel):
        return "expired"
    return state


def inside(store, number):
    return next((p for p in store.parcels if p["locker"] == number and state_of(store, p) in ("waiting", "expired")), None)


def is_free(store, locker):
    return not locker.get("broken") and inside(store, locker["number"]) is None


def shown(store, parcel):
    state = state_of(store, parcel)
    return {
        "id": parcel["id"],
        "name": parcel["name"],
        "phone": parcel["phone"],
        "size": parcel["size"],
        "locker": parcel["locker"],
        "code": six_digits(parcel["code"]),
        "state": state,
        "arrived": arrival_day(store, parcel).isoformat(),
        "days": days_of(store, parcel),
        "fee": "0.00" if state in ("expired", "returned") else f"{fee_of(store, parcel):.2f}",
        "last_day": last_day(store, parcel).isoformat(),
        "extended": bool(parcel.get("extended")),
    }


def codes_in_use(store):
    return {six_digits(p["code"]) for p in store.parcels if state_of(store, p) == "waiting"}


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
        "code": new_code(codes_in_use(store)),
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
    typed = typed_code(code)
    states = [(state_of(store, p), p) for p in store.parcels if six_digits(p["code"]) == typed]
    waiting = [p for state, p in states if state == "waiting"]
    if len(waiting) > 1:
        raise Refused(409, "code not unique")
    if not waiting:
        if any(state == "expired" for state, _ in states):
            raise Refused(410, "expired")
        raise Refused(404, "unknown code")
    parcel = waiting[0]
    fee = f"{fee_of(store, parcel):.2f}"
    if fee != "0.00" and paid != fee:
        raise Refused(402, "fee due", fee=fee)
    parcel.update(state="collected", closed=stamp(now()), paid=fee)
    store.save()
    return {"locker": parcel["locker"], "parcel": parcel["id"], "fee": fee}


def empty(store, number):
    parcel = inside(store, number)
    if parcel is None:
        raise Refused(404, "nothing in this locker")
    if state_of(store, parcel) == "waiting":
        raise Refused(409, "parcel is waiting")
    parcel.update(state="returned", closed=stamp(now()))
    store.save()
    return {"locker": number, "parcel": parcel["id"]}


def find(store, state=None, code=None):
    parcels = sorted(store.parcels, key=lambda p: (p["arrived"], p["id"]))
    if code is not None:
        parcels = with_code(parcels, code)
    return [shown(store, p) for p in parcels if state in (None, state_of(store, p))]


def get(store, ident):
    for parcel in store.parcels:
        if parcel["id"] == ident:
            return parcel
    raise Refused(404, "no such parcel")


def one(store, ident):
    return shown(store, get(store, ident))


def get_waiting(store, ident):
    parcel = get(store, ident)
    if state_of(store, parcel) != "waiting":
        raise Refused(409, "not waiting")
    return parcel


def renew_code(store, ident):
    parcel = get_waiting(store, ident)
    code = new_code(codes_in_use(store))
    parcel.update(old_codes=[*(parcel.get("old_codes") or []), parcel["code"]], code=code)
    store.save()
    queue(store, parcel, "code")
    return {"id": ident, "code": code}


def extend(store, ident, days):
    if type(days) is not int or not 1 <= days <= 7:
        raise Refused(400, "bad days")
    parcel = get_waiting(store, ident)
    if parcel.get("extended"):
        raise Refused(409, "already extended")
    sent = parcel.get("reminders") or (["first"] if parcel.get("reminded") else [])
    parcel.update(extended=days, reminders=["final before extension" if kind == "final" else kind for kind in sent])
    store.save()
    return {"id": ident, "last_day": last_day(store, parcel).isoformat()}


def wall(store):
    return [{"number": locker["number"], "size": locker["size"], "free": is_free(store, locker)} for locker in store.lockers]
