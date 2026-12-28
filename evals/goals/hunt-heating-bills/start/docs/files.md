# The folder of a house

## house.json

```json
{
  "flats": [
    {"id": "1L", "area": 62.5,
     "meters": [{"id": "A17"}, {"id": "N03", "unit": "MWh"}],
     "tenancies": [{"name": "Berg", "from": "2021-05-01", "to": "2025-05-31"}, {"name": "Lund", "from": "2025-06-01"}]}
  ],
  "years": [
    {"name": "2025", "from": "2025-01-01", "to": "2025-12-31", "costs": {"gas": "7123.40", "service": "312.00"}}
  ]
}
```

A tenancy without `to` goes on. The meters of a flat are in the order in which they were used.

## readings.csv

    date;meter;value
    2024-12-31;A17;48210
    2025-12-31;N03;11,204

What the meter showed, in its own unit, with a comma or a point.

## issued/

What was sent out. `issue` writes `issued/2025.json`:

```json
{"year": "2025", "bills": [{"flat": "1L", "name": "Berg", "days": 151, "kwh": 3310, "total": "498.12"}]}
```

A file in `issued/` is never changed, because that is the letter people have at home.
