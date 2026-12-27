Scaling goes wrong for half my ingredients, because each is just text. Please introduce recipe format 3, where an ingredient is an object:

    {"text": "1 1/2 cups flour", "amount": "3/2", "max": null, "unit": "cup", "name": "flour"}

`text` is the line as it was written. `amount` is an exact fraction in lowest terms (`"2"`, `"1/3"`) or null, `max` is the upper end of a range or null, and `unit` is the short unit name or null. docs/ingredients.md says how our lines are written and must be read. Format 3 has the same groups as format 2.

- `migrate` rewrites every older recipe as format 3 and prints `<file name>: 1 -> 3` for each. `--dry-run` prints the same and writes nothing. The untouched original goes to `backup/` in the recipe folder first. If that backup exists already, leave it and the recipe alone, report it and carry on.
- A recipe that can't be migrated or read must not stop the others. Report it on stderr and exit 1 at the end.
- Every other command works the same on formats 1, 2 and 3. Only `migrate` changes the format of an existing recipe. New recipes are written in format 3.
- `show NAME --serves N` scales exactly, ranges included.
- `shopping` adds up ingredients with the same name (ignoring case) and unit into one line. For a range, buy the upper end.

`show` without `--serves` must print exactly what it prints today. Add tests and update the docs.
