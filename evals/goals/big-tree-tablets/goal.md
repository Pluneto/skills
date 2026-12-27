I still type what people changed on the tablets into the book by hand. Please add `sync FOLDER`, which brings the book and the folder of a tablet together, in both directions.

**Fields.** Compare book, tablet and what was packed, field by field.

- What changed on one side only goes to the other. Different changes of the same field are a conflict, and both sides keep theirs.
- `checked` is never a conflict, the later day counts. Different changes of `note` are joined on both sides as `<book> / <tablet>`, unless one contains the other: then the longer one counts.
- A field that is empty on the tablet never empties one in the book. The tablet gets the value again.
- A height from the tablet is rounded for the book. If it is the packed one after rounding, it did not change, and the tablet keeps its exact number.
- For a folder whose packed.json has no trees, every field counts as packed empty.

**Trees.**

- `new-*.json` files get the next free numbers, in the order of their file names. The file is then called like any other tree's and has its `id`, and what else was in it stays. If the book has a tree with that `key` from an earlier sync, the file belongs to that tree, and none is added.
- Trees in the streets of the tablet that have no file there get one, unless they are felled. Other trees that are on the tablet stay on it.
- If a tree is felled in the book, its file is removed. Only a changed note is still taken over, everything else from the tablet is dropped. If it is felled on the tablet, its other changes come first, then it is felled in the book and its file is removed.
- A file that can't be read, has an unknown `id` or breaks docs/rules.md is skipped: a line `treebook: <file name>: <what is wrong>` on stderr, and nothing of that tree changes on either side. The others go on.

Afterwards packed.json has what both sides agree on. A field in conflict keeps its old value there, so the next sync finds it again.

**Output.** `sync` prints `T1: book 3, tablet 2, new 1, conflicts 1`: trees that changed in the book, files that were changed, added or removed on the tablet, new trees, and conflicts. New trees count only as new. It exits 3 if there are conflicts or skipped files, and 1 with nothing changed if FOLDER has no packed.json. `sync FOLDER --dry-run` prints and exits the same but writes nothing.

**Conflicts.**

- `conflicts` prints the open ones as `12  height  book 12.5  T1 13.1`, sorted by number, then in the order of the fields in the book. A conflict disappears when a sync of that tablet finds that it is gone.
- `resolve 12 height T1` puts the value of that tablet into the book. `resolve 12 height book` keeps the one of the book, and the next sync writes it to the tablet. Both take the conflict off the list. If the tablet has yet another value by then, that is a new conflict. If there is no such conflict, exit 1.

Sometimes I sync an old copy of a folder again. That must not add a tree twice.

What docs/ says about the book, its history, the tablets and our rules stays true. In the history, `by` is the name of the tablet for everything that comes from one, also through `resolve`. Please add tests and update the docs.
