# Editing sheets

People write their sheets by hand, and send them around by mail.

- A command changes only the lines it has to change. Comments, empty lines, spacing and order stay as they are.
- A sheet keeps its line endings, Windows or Unix, and its permissions. It is replaced in one go.
- A sheet with problems is never edited. The command prints the problems like `check` does and exits with 1.
- A command never leaves a sheet with problems behind. It refuses instead.
- Lines we write look like the ones in the examples: two spaces between number, time, changes and note, and a comma
  and a space between changes. Numbers have no needless zeros: `2.5`, `3`.
