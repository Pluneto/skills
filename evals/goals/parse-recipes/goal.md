The kitchen needs two new commands.

`scale FILE --serves N` prints the recipe for N people. The amounts of the ingredients and those in braces in the method change and are written the way `docs/format.md` says, and so does the number of people. Everything else stays exactly as it is in the file, comments, spacing and line ends too, because we save it as a new recipe. For the number it already has, the output is the file itself. A recipe that doesn't say for how many it is can't be scaled; that is a problem in the file.

`shop FILE...` prints one shopping list for several recipes. `soup.cook:12` means the soup for 12 people, `soup.cook` as it is in the file.

- One line per ingredient, like `- 1.2 kg leeks`, in alphabetical order of the names. Case and the note make no difference.
- Grams and kilos add up, so do millilitres and litres; other units only add up with themselves. What can't be added gets its own line, and so does an ingredient without an amount: `- salt`.
- Of a range, buy the upper end.
- Add first, then round up: to hundredths for kg and l, to whole numbers for everything else.
- Ingredients of other recipes (`@pastry.cook`) are on the list too, as often as they are made, and so on for theirs. A recipe that ends up needing itself is a problem in the file.

Add tests and update the README.
