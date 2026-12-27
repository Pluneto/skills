# API

All answers are JSON unless noted. The shop that asks is in the header `X-Shop`. Capitals
and spaces around the id do not matter: tills send `Harbour`, `harbour` and `HARBOUR `.
Without the header the answer holds list prices. An unknown shop gets 403.

## Asking for prices

- `GET /prices?category=drinks&currency=GBP`: `{"currency": "GBP", "items": [{"sku", "name", "price"}]}`,
  in the order of the data file. Both parameters are optional.
- `GET /prices/SKU?currency=GBP`: `{"sku", "name", "price", "currency"}`, or 404.
- `GET /prices.csv?category=drinks&currency=GBP`: the same list as CSV with the columns `sku,name,price`.
- `POST /quote` with `{"currency": "GBP", "lines": [{"sku": "tea", "quantity": 3}]}`:
  `{"currency": "GBP", "total": "21.60"}`. The total is the sum of price times quantity.
  Quotes are never cached.

An unknown currency gets 400.

## How a price is made

List price, minus the discount of the shop, minus the promotion that is running, but
never less than `floor`. Then it is converted, and only at the very end rounded to two
decimals, half up. A promotion runs from `from` up to, but not including, `until`. When
several run, the highest percentage counts.

## Changing things

- `PUT /products/SKU` with any of `name`, `category`, `price`, `floor`: changes the product, or creates it
- `PUT /shops/ID` with `{"discount": 15}`: changes or creates a shop
- `PUT /rates/CUR` with `{"rate": "0.85"}`
- `POST /promotions` with `sku`, `percent`, `from`, `until`

They answer 200 with `{"ok": true}`. The change is saved before the answer is sent.

## Caching

- Answers to `GET` have `X-Cache: hit` or `X-Cache: miss`. Asking the same thing again
  is a hit. The order of parameters does not matter and parameters we do not know are ignored.
- An answer is never out of date: a change to a product, shop, rate or promotion, and
  the start or end of a promotion, show in the very next answer.
- Only answers with status 200 are kept.
- At most 100 answers are kept. `GET /health` tells how many: `{"status": "ok", "cached": 12}`.
- Every 200 answer has an `ETag`. A request with that tag in `If-None-Match` gets 304
  without a body as long as the answer would be the same.
