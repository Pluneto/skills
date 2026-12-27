In our library database the authors of a book are one text field, so the same person is in there five times with different spelling. Please give authors a table of their own (schema version 3).

- Existing databases, version 1 and 2, are upgraded by the first command that opens them. Everything people have in them must still be there and work as before: loans, members, the log, book numbers.
- Names that differ only in capitals or spacing are one author. Keep the spelling from the book with the lowest number. The order of authors within a book stays. Someone named twice in one book counts once, and empty names are nobody.
- Before upgrading, save a complete copy of the database as `<database file>.v2.bak` (or `.v1.bak`). If that can't be done, don't upgrade, and exit 1. A failed upgrade must leave the database as it was.
- Two people often start a command at the same moment, also right after the update. Both must work.
- New command `authors`: one line per author who has a book, `<name>: <number of books>`, sorted by name ignoring capitals.
- New command `rename-author OLD NEW`: renames in all books. If NEW is an author already, the two become one. If OLD doesn't exist, exit 1.
- The output of `find`, `loans`, `log` and `export` keeps its form, with the authors separated by `; `.

Add tests, including for old databases, and update the docs.
