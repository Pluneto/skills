import csv
import io
import json
from decimal import Decimal

from .pricing import apply_discounts, shown


class Refused(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


def rate_for(catalog, query):
    currency = query.get("currency") or catalog.data["currency"]
    rate = catalog.rate(currency)
    if rate is None:
        raise Refused(400, f"unknown currency {currency}")
    return currency, rate


def price_rows(catalog, shop, query):
    currency, rate = rate_for(catalog, query)
    rows = []
    for product in catalog.products(query.get("category") or None):
        product = apply_discounts(product, shop, catalog.promotions(product["sku"]))
        rows.append({"sku": product["sku"], "name": product.get("name", ""), "price": shown(product, rate)})
    return currency, rows


def as_json(value):
    return "application/json", json.dumps(value, ensure_ascii=False).encode()


def price_list(catalog, shop, query):
    currency, rows = price_rows(catalog, shop, query)
    return as_json({"currency": currency, "items": rows})


def price_csv(catalog, shop, query):
    _, rows = price_rows(catalog, shop, query)
    out = io.StringIO()
    writer = csv.DictWriter(out, ["sku", "name", "price"])
    writer.writeheader()
    writer.writerows(rows)
    return "text/csv; charset=utf-8", out.getvalue().encode()


def one_price(catalog, shop, query, sku):
    currency, rate = rate_for(catalog, query)
    product = catalog.product(sku)
    if product is None:
        raise Refused(404, f"no product {sku}")
    product = apply_discounts(product, shop, catalog.promotions(sku))
    return as_json({"sku": sku, "name": product.get("name", ""), "price": shown(product, rate), "currency": currency})


def quote(catalog, shop, order):
    currency, rate = rate_for(catalog, order)
    total = Decimal(0)
    for line in order["lines"]:
        product = catalog.product(line["sku"])
        if product is None:
            raise Refused(404, f"no product {line['sku']}")
        product = apply_discounts(product, shop, catalog.promotions(line["sku"]))
        total += Decimal(shown(product, rate)) * line["quantity"]
    return as_json({"currency": currency, "total": str(total)})
