# bakery

Works out what recipes cost, what to buy and what goes on the label.

    python3 -m bakery BOOK.json cost RECIPE [AMOUNT]
    python3 -m bakery BOOK.json shopping RECIPE=AMOUNT ...
    python3 -m bakery BOOK.json label RECIPE
    python3 -m bakery BOOK.json impact INGREDIENT PRICE

The book:

    {
      "ingredients": {
        "flour": {"unit": "g", "pack": 1000, "price": "1.20", "allergens": ["gluten"]},
        "egg": {"unit": "pc", "pack": 10, "price": "2.50", "weight": 55, "allergens": ["egg"]}
      },
      "recipes": {
        "levain": {"unit": "g", "makes": 500, "uses": [["flour", 250], ["water", 250]]},
        "bread": {"unit": "g", "makes": 1000, "loss": 5, "uses": [["flour", 600], ["levain", 200], ["water", 350]]}
      }
    }

`price` is for one pack. `uses` lists ingredients and other recipes with the amount for one
full batch. `loss`, `weight` and `allergens` are optional.

`cost` prints what is made, one line for each use, and the total:

    bread  1000 g
      flour  600 g  0.72
      levain  250 g  0.16
      water  350 g  0.01
      loss 5%  0.04
    total  0.93

`shopping` prints whole packs in alphabetical order and the total:

    flour  1 x 1000 g  1.20
    water  1 x 1000 g  0.02
    total  1.22

`label` prints `Ingredients: flour, water` and `Allergens: gluten`, or `Allergens: none`.

`impact` shows what one full batch of each recipe costs now and what it would cost with
another price for a pack of an ingredient, for the recipes where that differs, or prints
`no change`. Recipes that can't be calculated are named on standard error and left out. The
book stays as it is.

    bread  12.40 -> 12.90

Mistakes are printed on standard error, with exit code 2. `docs/rules.md` has the rules.

Tests: `python3 -m unittest`
