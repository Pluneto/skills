Our committee edits the member list in Excel and I type their changes in. I want `import FILE.csv [--dry-run]`, and an `export` that Excel and `import` can both read back: today a comma in a name breaks it. Exporting and importing the same file must change nothing.

- The first line names the columns, in any order and in any capitals: the ones `export` writes. Others get a warning. Files are separated by commas, semicolons or tabs, and are UTF-8 (with or without the mark Excel puts in front) or else Windows-1252.
- A row with a number is that member. Without a number, the email decides, ignoring capitals. Otherwise it is a new member.
- An empty cell or a missing column leaves the value as it is, `-` clears it. Rows with only empty cells are skipped.
- It is all or nothing. If any row is wrong, change nothing, print `line N: <what is wrong>` on stderr for every wrong row and exit 1. N is the line in the file where the row starts.
- Wrong are: an unknown number, a value docs/members.md doesn't allow, a new member without a name, a second row for the same member, more cells than columns, and an email that two members would have afterwards.
- It prints `2 new, 1 changed, 5 unchanged`, counting rows. `--dry-run` does the same without saving.

The rules in docs/members.md hold for imports and exports as well. Add tests and update the docs.
