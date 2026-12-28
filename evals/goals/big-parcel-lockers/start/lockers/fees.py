from decimal import Decimal

from .clock import now, parse

FREE_DAYS = 3
LAST_DAY = 7
PER_DAY = Decimal("0.50")
MOST = Decimal("4.00")


def days_since(parcel, moment):
    return (moment.date() - parse(parcel["arrived"]).date()).days


def fee_after(days):
    return min(max(days - FREE_DAYS, 0) * PER_DAY, MOST)


def days_of(parcel):
    closed = parcel.get("closed")
    return days_since(parcel, parse(closed) if closed else now())


def fee_now(parcel):
    return fee_after(days_of(parcel))
