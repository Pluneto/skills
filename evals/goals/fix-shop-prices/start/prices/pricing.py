from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal


def moment(text):
    return datetime.fromisoformat(text)


def running(promotions, now=None):
    now = now or datetime.now(timezone.utc)
    return [p for p in promotions if moment(p["from"]) <= now < moment(p["until"])]


def reduced(price, percent):
    return price * (100 - Decimal(str(percent))) / 100


def apply_discounts(product, shop, promotions):
    price = Decimal(product["price"])
    if shop:
        price = reduced(price, shop.get("discount", 0))
    active = running(promotions)
    if active:
        price = reduced(price, max(p["percent"] for p in active))
    product["price"] = str(max(price, Decimal(product.get("floor") or 0)))
    return product


def shown(product, rate):
    return str((Decimal(product["price"]) * Decimal(rate)).quantize(Decimal("0.01"), ROUND_HALF_UP))
