from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from .clock import now, parse

FREE_DAYS = 3
LAST_DAY = 7
PER_DAY = Decimal("0.50")
MOST = Decimal("4.00")


def day_at_wall(store, moment):
    return moment.astimezone(ZoneInfo(store.zone)).date()


def arrival_day(store, parcel):
    return day_at_wall(store, parse(parcel["arrived"]))


def days_of(store, parcel):
    closed = parcel.get("closed")
    return (day_at_wall(store, parse(closed) if closed else now()) - arrival_day(store, parcel)).days


def last_day_number(parcel):
    return LAST_DAY + (parcel.get("extended") or 0)


def last_day(store, parcel):
    return arrival_day(store, parcel) + timedelta(days=last_day_number(parcel))


def fee_after(days):
    return min(max(days - FREE_DAYS, 0) * PER_DAY, MOST)


def fee_of(store, parcel):
    if parcel.get("paid") is not None:
        return Decimal(parcel["paid"])
    return fee_after(days_of(store, parcel))
