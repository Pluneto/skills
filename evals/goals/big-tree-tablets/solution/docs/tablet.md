# The folder of a tablet

One file for each tree, `tree-0012.json`:

```json
{"id": 12, "species": "lime", "street": "Mill Lane", "height_cm": 1250, "girth_cm": 180, "checked": "2026-03-02",
 "felled": null, "note": "near the bridge"}
```

- The app writes `null` or leaves a key out when it doesn't know something, and `""` for an empty note.
- The app adds keys of its own, such as `gps`. They are not for the book, and they stay in the file.
- People measure with a laser, so heights on the tablet can be more exact than in the book: `1254`.
- A tree that was found on the way is in `new-<something>.json`. It has `"id": null` and a `key`, a text that no other
  tree has.
- Trees that are felled are not packed.

`packed.json` is written by `pack` and `sync`. It has what the book and the tablet agreed on last:

```json
{"tablet": "T1", "streets": ["Mill Lane"], "trees": {"12": {"species": "lime", "street": "Mill Lane", ...}}}
```

`trees` has the same keys as the files of the trees. Folders that were packed before 2025 have
only `tablet` and `streets` in it.

## Sync

- A field that changed on one side goes to the other. Changed on both, it is a conflict: both sides keep theirs, and
  `packed.json` keeps the old value, until somebody settles it.
- The later day of `checked` counts. Two new notes are joined with ` / `.
- What is empty on the tablet never empties the book.
- Heights are rounded for the book. The tablet keeps its exact number.
- Trees with a new file get a number. Trees that are felled leave the tablet.
- A file that isn't correct is skipped with everything that belongs to its tree.
