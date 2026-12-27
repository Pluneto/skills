# Recipe files

Format 1 has no `version`:

```json
{"title": "Pancakes", "serves": 4, "ingredients": ["2 cups flour", "3 eggs"], "steps": ["Mix.", "Fry."]}
```

Format 2 puts ingredients in groups. `group` is null for ingredients without a heading:

```json
{"version": 2, "title": "Pie", "serves": 6,
 "ingredients": [{"group": "Crust", "items": ["200 g flour"]}, {"group": null, "items": ["1 pinch salt"]}],
 "steps": ["Bake."]}
```

Format 3 has the same groups, and each ingredient is an object. New recipes are written this way:

```json
{"text": "1 1/2 cups flour", "amount": "3/2", "max": null, "unit": "cup", "name": "flour"}
```

`text` is the line as written, `amount` and `max` are exact fractions in lowest terms or null. How a line
is read is in [ingredients.md](ingredients.md). `migrate` turns older recipes into format 3 and puts the
originals in `backup/`. Other commands never change the format of a recipe.

- `serves` can be missing when nobody wrote it down. Such a recipe can't be scaled.
- `rating` (1 to 5) is there once the recipe was rated.
- The tablet app adds keys of its own, such as `photo`. Keys we don't know are kept.
- A file with a higher `version` than we know comes from a newer cookbook. We don't guess: it is a problem
  with that recipe, and it is never written to.
- Files are UTF-8, replaced in one go, and keep their permissions.
