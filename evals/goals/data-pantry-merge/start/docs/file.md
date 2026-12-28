# The pantry file

```json
{
  "version": 1,
  "updated": "2026-03-01T10:00:00",
  "items": {
    "eggs": {"qty": 10, "unit": "pcs", "place": "fridge", "min": 6}
  }
}
```

- `unit`, `place` and `min` can be missing. Quantities are whole numbers.
- The display in the kitchen reads this file too. It shows what is in `items`, and only understands `version` 1. It
  ignores keys it doesn't know. It keeps a key `display` in the file, which we leave alone.
- `updated` is the time of the last change, in UTC, like every time in this file. For tests, `PANTRY_NOW` replaces
  the clock.
- A file with a higher `version` is from a newer pantry. We don't touch it.
- The file is replaced in one go.
