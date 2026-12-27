# cookbook

Recipes as JSON files in one folder. Python 3 standard library only.

    python3 -m cookbook list
    python3 -m cookbook show pancakes [--serves 6]
    python3 -m cookbook add "Garlic bread" --serves 2 --ingredient "3 cloves garlic" --ingredient "1 baguette" --step "Bake."
    python3 -m cookbook rate pancakes 4
    python3 -m cookbook shopping pancakes garlic-bread
    python3 -m cookbook migrate [--dry-run]

Recipes live in `recipes/`, or in the folder named by `COOKBOOK`. A recipe is called by its file name
without `.json`. The folder is shared with a tablet app, so the format matters: see
[docs/format.md](docs/format.md) and [docs/ingredients.md](docs/ingredients.md).

`shopping` adds up ingredients with the same name and unit. `migrate` brings old recipes to format 3 and
keeps the originals in `backup/`.

Exit code 0 is success, 1 is a problem with a recipe, 2 a wrong command line. Problems are printed to
stderr as `cookbook: <message>`.

Tests: `python3 -m unittest`
