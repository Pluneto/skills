# museum

The catalogue of a small museum: which objects there are and where they are kept.

Several programs use it. They all get the path of `collection.json`. The data is in
`collection.db` next to it. `MUSEUM_NOW` can hold a time such as `2026-11-03T14:05:00Z` to use instead
of the clock.

    python3 -m museum.desk collection.json COMMAND ...
    python3 -m museum.labels collection.json PLACE
    python3 -m museum.stocktake collection.json SCAN.txt
    python3 -m museum.website collection.json

The restoration workshop and the ticket shop have programs of their own, which use
`museum.Collection` directly.

## Desk

    add ID TITLE PLACE [--size N] [--by NAME]
    show ID
    find WORDS
    move ID PLACE [--by NAME]
    history ID
    where ID DAY
    lend ID TO UNTIL
    back ID
    places
    add-place PLACE [--capacity N]
    rename-place PLACE NAME [--by NAME]
    move-place PLACE PARENT [--by NAME]
    remove-place PLACE

`show` prints

    1987.12  Bronze bell
    place  Main house / Room 3 / Shelf B
    loan   City Museum until 2026-12-01

and leaves out the last line when the object is not on loan. `find` prints a line
`1987.12  Bronze bell` for each object, `places` prints

    Main house  40 of 100
    Main house / Room 3  12

with the capacity where there is one. `history` prints

    2026-11-03 14:05  Depot -> Main house / Room 3  moved (anna)

with `-` for no place and `(unknown)` without a name, `where` the place on a day or `unknown`.
`/` as the parent of `move-place` is the first level. The other commands print `done`.

## The other programs

- `labels` prints `1987.12 | Bronze bell | Shelf B` for every object in a place. Titles of more
  than 24 characters are cut to 23 and get `…` at the end.
- `stocktake` compares a scan with the catalogue. The first line of the scan is the place, the
  others are the numbers that were found there. It prints `missing 1987.12`,
  `not expected 1990.3 (Depot / Shelf 1)` or `unknown 77`, in this order of kinds, and the exit
  code is 1 if there was anything to print. An object on loan is not missing.
- `website` prints a CSV `id,title,place` of everything that is not on loan. `place` is only the
  first level.

All programs print a mistake on standard error and end with exit code 2.

- `docs/api.md`: `museum.Collection`
- `docs/places.md`: the rules for places
- `docs/data.md`: the files

Tests: `python3 -m unittest`
