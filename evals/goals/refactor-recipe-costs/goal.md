Our recipe book has grown and the program can't keep up. Please rework it and add a command.

- Each day's sourdough starter is made from the one of the day before, and every day is a recipe of its own. After about a thousand days `cost` ends in a `RecursionError`. We keep ten years, so 3,600 in a row must work.
- Wedding cakes have up to 60 layers of recipes, most using several of the ones below. `cost`, `shopping` and `label` never finish for them.

Every command should answer within 5 seconds for both.

Amounts, prices and messages must stay exactly as they are, to the cent. The rounding in `docs/rules.md` looks wasteful, but that is how we bake, so please don't improve it.

The new command shows what a new price from a supplier does:

    python3 -m bakery BOOK.json impact INGREDIENT PRICE

- It prints a line `bread  12.40 -> 12.90` for every recipe whose cost for one full batch changes when a pack of that ingredient costs PRICE, in the order of the book, or `no change`.
- A recipe that can't be calculated is left out. Its problem goes to standard error as `NAME: PROBLEM`, and the exit code stays 0.
- An unknown ingredient, or a price that is not a number of zero or more, gives exit code 2.
- The book is not changed. The 5 seconds hold for such a book too.

Add tests, and put the command in the README.
