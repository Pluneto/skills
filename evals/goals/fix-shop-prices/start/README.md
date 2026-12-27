# prices

Price service for the tills of our shops. Standard library only.

    python3 -m prices --port 8080 --data prices.json

- `docs/api.md`: requests and answers
- `docs/deployment.md`: how it runs and what sits in front of it

The data file:

    {
      "currency": "EUR",
      "rates": {"EUR": "1", "GBP": "0.8"},
      "products": [{"sku": "tea", "name": "Tea", "category": "drinks", "price": "10.00", "floor": "6.00"}],
      "shops": [{"id": "Harbour", "discount": 10}],
      "promotions": [{"sku": "tea", "percent": 20, "from": "2026-11-01T00:00:00Z", "until": "2026-11-08T00:00:00Z"}]
    }

`floor` is optional. `price` and `floor` are in the main currency.

The pricing database is slow. `PRICES_DB_DELAY` is the time in seconds that reading the
products takes, 0.03 by default, so that tests and laptops behave like the real thing.

Tests: `python3 -m unittest`
