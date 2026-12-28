# Recipe files

    title: Leek soup
    serves: 4

    # from grandmother's book, 1962
    - 500 g leeks, sliced
    - 1 1/2 l stock
    - 2-3 cloves garlic
    - =1 bay leaf
    - 1/2 @pastry.cook
    - salt

    Fry the leeks, add {250 ml} of the stock and cook for 20 min.

- Lines at the top such as `title: ...` are facts. `serves` says for how many people the recipe is. It may have words after the number, as in `serves: 4 people`. Files from the old program say `for: 4` instead.
- A line that starts with `#` is a comment, whatever is in it.
- A line that starts with `- ` is an ingredient: an amount, a name, and perhaps a note after the first comma. The amount can be missing.
- Everything else is the method. `{250 ml}` marks an amount in it. It is a part of what the ingredients already say. Braces with anything but an amount in them are just text. Numbers without braces, like `20 min`, are not amounts.

## Amounts

- A number is written `3`, `1.5`, `1/2`, `1 1/2`, `½` or `1½`. A range is `2-3`.
- A unit can follow, with or without a space: `500g`, `500 g`. The units and their other spellings are in `cook/amounts.py`. Without a unit it is a number of pieces.
- `=` in front means that the amount is the same for any number of people: one bay leaf is enough for a big pot too.
- `@pastry.cook` is another recipe, in a file seen from the folder of this one. The amount says how many times it is made; without an amount that is once. What has a `=` in it stays the same then too.

## How amounts are written

- `g` and `ml` as whole numbers. From 1000 on they become `kg` and `l`, with at most two decimals: `1.25 kg`. `kg` and `l` below 1 become `g` and `ml`.
- Everything else, pieces and other recipes too, in quarters: `1/4`, `1/2`, `3/4`, `1 1/2`.
- To the nearest, and up when it is right in between. Never to nothing: the least is `1 g`, `1 ml` or `1/4`.
- A range has one unit, the one its upper end gets: `0.9-1.2 kg`. When both ends come out the same it is one amount.
