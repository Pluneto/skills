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

## History

`history` makes it possible to merge pantry files:

- `start` is what `items` was before the first recorded command.
- `commands` has every command that changed something, with a unique `id`, its `time`, and a `turn` that grows with
  every command and keeps commands of the same second in order.

`items` is always the result of all commands, applied to `start` in the order of time. A command that is refused at
its place in that order does nothing. `merge` puts the commands of both files together. Where two files have a
different `start` for an item, the lower quantity counts.
