# The book

`trees.csv` is opened with a spreadsheet too, so it is separated by `;`, has a comma in numbers and days like
`02.03.2026`:

```
number;species;street;height;girth;checked;felled;note
12;lime;Mill Lane;12,5;180;02.03.2026;;"near the bridge; leans"
```

- `height` is in metres with one decimal, `girth` in whole centimetres.
- Files from before 2024 have no column `felled` and are written with a point in numbers (`12.5`). They are read as
  they are and get the new form with the next change.
- The gardeners add columns of their own, such as `sponsor`. We keep them, with their place and content.
- The number of a tree is on a plate on its trunk. It is given once. `next.txt` has the next one, and is missing in
  old folders.
- Trees are never deleted, only felled.

`history.csv` gets a line for every change of a field: `day;by;number;field;old;new`, written like in the book. For a
new tree there is one line for each field that isn't empty, with nothing as `old`. `by` is `office`, or the name of
the tablet if a change comes from one. Changes that change nothing are not written down.

`keys.json` has the key of each tree that was found with a tablet, and its number. `conflicts.json` has the open
conflicts, and those that were settled for the book until the next sync of the tablet.

Files are UTF-8 and replaced in one go.
