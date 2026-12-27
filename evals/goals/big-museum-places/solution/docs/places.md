# Places

A place is written as a path: `Main house / Room 3 / Shelf B`. The levels are separated by `/`.

- Capitals make no difference, and neither do spaces around a level or several spaces in a row.
  `main house/room  3` is the same place as `Main house / Room 3`.
- A place is always shown in the way in which it was first written, with ` / ` between the levels.
- A name can't be empty and can't have a `/` in it.
- Two places in the same parent can't have the same name.

## Capacity

A place can have a capacity. The sizes of all objects in it and below it count. An object on loan
keeps its space, because it comes back.

An object is refused when it does not fit in the place or in any place above it. The message
names the innermost place that has no room: `no room in 'Main house / Room 3'`.

Some places hold more than they should since the capacity was lowered. That is allowed to stay
so. An object may also be moved from one shelf to another inside such a place, because the place
does not get fuller by that.

## Loans

An object on loan can't be moved: `1987.12 is on loan`. When its place is moved or gets another name, it
goes along.
