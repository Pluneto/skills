# collection.db

An SQLite file. It is made from `collection.json` when a program opens the collection for the first
time. After that `collection.json` is only a backup.

# collection.json

    {
      "places": [{"place": "Main house / Room 3", "capacity": 20}],
      "objects": [
        {"id": "1987.12", "title": "Bronze bell", "place": "Main house / Room 3 / Shelf B", "size": 2,
         "loan": {"to": "City Museum", "until": "2026-12-01"}}
      ]
    }

The file has grown over ten years:

- `places` lists only places that were made with `add-place`. A place also exists when an object is
  in it, or when it is a parent of a place that exists. `places` can be missing.
- The same place can be written in different ways. The first one counts, and `places` comes before
  `objects`.
- `size` can be missing, then it is 1. `loan` can be missing or `null`.
- Until 2022 a loan was a text: `"loan": "City Museum until 2026-12-01"`.
