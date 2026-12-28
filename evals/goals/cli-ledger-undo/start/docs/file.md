# The ledger file

```json
{
  "version": 1,
  "next_id": 3,
  "entries": [
    {"id": 1, "date": "2026-03-01", "cents": 1250, "category": "food", "note": "market"},
    {"id": 2, "date": "2026-03-02", "cents": 900, "category": "bus", "note": ""}
  ],
  "budgets": {"food": 30000}
}
```

- Amounts are whole cents.
- `next_id` is the number the next entry gets. An entry number is written on the paper receipt, so a
  number that was handed out is never given to a different entry, even when the first one is gone.
- Files from before 2025 have no `next_id` and no `budgets`. They are read as they are and get both on
  the next change.
- The phone app keeps keys of its own in the file, at the top level and inside entries. We carry them
  along untouched.
- The ledger is private. Whatever we write next to it (temporary files, copies) gets the same
  permissions as the ledger itself.
- Two terminals may run commands at the same moment. Everything that writes holds the lock from
  `store.locked()` from reading to writing.
- A file is replaced in one go, never written in place.
