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

- `serves` can be missing when nobody wrote it down. Such a recipe can't be scaled.
- `rating` (1 to 5) is there once the recipe was rated.
- The tablet app adds keys of its own, such as `photo`. Keys we don't know are kept.
- A file with a higher `version` than we know comes from a newer cookbook. We don't guess: it is a problem
  with that recipe, and it is never written to.
- Files are UTF-8, replaced in one go, and keep their permissions.
