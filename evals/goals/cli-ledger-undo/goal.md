I keep recategorising or importing the wrong thing in my ledger and then have to repair the file by hand. Please add undo to it.

- `undo` reverses the last command that changed the ledger, `undo 3` the last three. `redo` and `redo 3` bring undone commands back. Each command counts as one step, however many entries it touched. If there are fewer steps than asked for, change nothing and exit 1.
- For each step print a line `undid: ` or `redid: ` followed by the command as it was typed, for example `undid: rm 12`.
- `history` prints the commands that can still be undone, newest first, one per line in the same form.
- After an undo, any new change drops the undone commands, so `redo` has nothing left.
- A command that ends up changing nothing (an import where everything is already there, an edit to the same value) is not a step.
- Keep the last 50 steps, in a file next to the ledger called `<ledger file name>.history`.
- Sometimes my phone app or I change the ledger file directly. If the file is not what the last command left behind, `undo` and `redo` must refuse with exit 1 and leave it alone, because they would throw that edit away.

It has to work with the ledger files I already have, including the old ones. Add tests and update the README.
