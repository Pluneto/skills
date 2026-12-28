# Rules

## Making

- A recipe is made in quarters of a batch. What is needed is rounded up to the next
  quarter, and what is left over is thrown away.
- This happens at every place where a recipe is used, each by itself. If two recipes, or
  two lines of the same recipe, need a little levain, it is made twice.
- An amount given on the command line is rounded up in the same way. Without an amount
  one full batch is made.
- A line with the amount 0 is a reminder for the baker. It is left out everywhere, even if
  nobody knows what it stands for.
- If an ingredient and a recipe have the same name, the recipe is meant.

## Cost

- An ingredient costs its share of a pack, rounded up to the next cent on every line.
- Another recipe costs what it costs to make the quarters that are needed.
- `loss` is a percentage of the sum of the lines, rounded to the nearest cent, half a cent
  up. It is added in every recipe that has it, also when the recipe is used in another.

## Shopping

The amounts of an ingredient are added up exactly, for everything on the command line
together, and only then rounded up to whole packs. Loss is not bought.

## Label

- For one full batch, the heaviest ingredient comes first. A gram and a millilitre weigh
  the same, a piece has its `weight`. The same weight is in alphabetical order.
- Ingredients with less than 2% of the total weight come last, in alphabetical order.
- Allergens are in alphabetical order.

## Mistakes

- `no recipe 'x'` for a recipe that is not in the book
- `bread uses unknown 'x'`
- `loop: bread > levain > starter > levain` when a recipe needs itself. The way starts with
  the recipe that was asked for.
- `bad amount 'x'` for an amount that is not a number above 0

The lines of a recipe are followed from top to bottom, each one all the way down before
the next, and the first mistake is reported. Mistakes elsewhere in the book do not matter.
