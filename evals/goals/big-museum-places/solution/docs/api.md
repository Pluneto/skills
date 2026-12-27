# museum.Collection

    from museum import Collection, NotFound, Refused
    collection = Collection("collection.json")

- `add(object_id, title, place, size=1, by=None)`: `Refused` when the number exists
- `get(object_id)`: one object
- `find(text)`: the objects whose title has every word of the text, or whose number starts with it
- `move(object_id, place, by=None)`
- `lend(object_id, to, until)` and `bring_back(object_id)`, `until` is a day such as `2026-12-01`
- `objects_in(place)`: the objects in a place and everywhere below it
- `places()`: a list of `{"place": "Main house / Room 3", "capacity": None, "used": 12}`
- `add_place(place, capacity=None)`: parents that are missing are made too. For a place that exists
  it only changes the capacity, if there is one in the call.
- `rename_place(place, name, by=None)`
- `move_place(place, parent, by=None)`: puts a place with everything in it under another one, or on the
  first level when `parent` is `None`. `Refused` when the parent is the place itself or in it, when
  there is a place with that name, or when there is no room
- `history(object_id)`: the changes of place, oldest first, as dicts with `at`, `by`, `from`, `to` and
  `why`, which is `added`, `moved`, `renamed` or `place moved`
- `where(object_id, day)`: the place at the end of a day in UTC as it was called then, `None` before
  the object was added
- `remove_place(place)`: `Refused` when there is an object or another place in it

An object is a dict:

    {"id": "1987.12", "title": "Bronze bell", "place": "Main house / Room 3 / Shelf B", "size": 1,
     "loan": {"to": "City Museum", "until": "2026-12-01"}}

`loan` is `None` when it is in the house. The dict is a copy, changing it changes nothing.

`NotFound` is raised for an object or a place that does not exist, `Refused` for something that is
not allowed, `ValueError` for a value that makes no sense, such as an empty title or a size below 1.
After any of them the collection is as it was before.

Capitals make no difference in numbers of objects: `a.12` is `A.12`. In `find` neither capitals
nor accents make a difference, so `cafe` finds `Café sign`.

Lists of objects are sorted by number, and digits in a number count as a number: `1987.2` comes
before `1987.12`. `places()` is sorted level by level in the same way, a place comes before what is
in it.

Every call sees what other programs have changed up to then. A `Collection` can be kept open for
days.
