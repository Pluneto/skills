Our catalogue lives in one JSON file that five programs read and rewrite. Twice this year two of them saved at the same time and somebody's work was gone. And since the file only knows where an object is now, nobody can say where it was last spring. I would like a new storage under `museum.Collection`, and two things on top of it that need it.

**Storage**

- Everything goes into an SQLite file next to the JSON file, with the same name but `.db` at the end. The programs still pass the path of `collection.json`, also the ones we can't change.
- The first program that opens the collection takes over the JSON file by itself. After that the JSON file is neither read nor changed again, we keep it as a backup.
- If the first two programs start together, or one is stopped during the takeover, nothing may be missing or double afterwards.
- If the JSON file can't be read, the programs say so as they do today, and no `.db` file is left behind.
- Several programs can change things at the same time. No change is lost, and a capacity is never exceeded because of it.
- Everything in `docs` stays true, and calls and output stay the same.

**History**

- `history(object_id)` gives a list, oldest first: `{"at": "2026-11-03T14:05:00Z", "by": "anna", "from": "Depot", "to": "Main house / Room 3", "why": "moved"}`. The time is in UTC.
- There is an entry for every object whose place, as it is shown, changes, so also for everything inside a place that gets another name. `why` is `added`, `moved`, `renamed` or `place moved`. For `added`, `from` is `None`.
- `from` and `to` are what the places were called at that moment. Later changes don't touch them.
- If nothing changes, for example because the object is already there, there is no entry.
- `add`, `move` and `rename_place` get a last argument `by=None`, and the desk gets `--by NAME` for them.
- Objects from the JSON file start with an empty history.
- `where(object_id, day)` gives the place at the end of that day (UTC), as it was called then. Before the day on which an object was added it is `None`. For an object from the JSON file, the time before its first entry counts as the place it was in when we took it over.
- At the desk, `history ID` prints lines like `2026-11-03 14:05  Depot -> Main house / Room 3  moved (anna)`, with `-` for no place and `(unknown)` without a name. `where ID DAY` prints the place or `unknown`.

**Moving a whole place**

- `move_place(place, parent, by=None)` puts a cabinet with everything in it under another place. With `None` as parent it becomes a first level. At the desk it is `move-place PLACE PARENT [--by NAME]`, with `/` for the first level.
- Its capacity and everything inside go along, also objects that are on loan.
- `Refused` if the new parent is the place itself or inside it, if there is already a place with that name, or if there is no room. For the room everything inside counts, and the places it was already in do not get fuller.
- If it is already there, nothing happens.

For tests the variable `MUSEUM_NOW` can hold a time like the one above, which is then used instead of the clock.

Please add tests and bring the docs up to date.
