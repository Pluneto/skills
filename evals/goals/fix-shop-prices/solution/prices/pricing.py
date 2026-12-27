from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


def moment(text):
    return datetime.fromisoformat(text)


def exact(value):
    return Decimal(str(value))


def is_number(value, least=0, most=None):
    try:
        number = exact(value)
    except InvalidOperation:
        return False
    return number.is_finite() and number >= least and (most is None or number <= most)


def is_moment(value):
    try:
        return moment(value).tzinfo is not None
    except (TypeError, ValueError):
        return False


def running(promotions, now=None):
    now = now or datetime.now(timezone.utc)
    return [p for p in promotions if moment(p["from"]) <= now < moment(p["until"])]


def reduced(price, percent):
    return price * (100 - exact(percent)) / 100


def price_for(product, shop, promotions):
    price = exact(product["price"])
    if shop:
        price = reduced(price, shop.get("discount", 0))
    active = running(promotions)
    if active:
        price = reduced(price, max(exact(p["percent"]) for p in active))
    return max(price, exact(product.get("floor") or 0))


def shown(price, rate):
    return str((price * exact(rate)).quantize(Decimal("0.01"), ROUND_HALF_UP))
