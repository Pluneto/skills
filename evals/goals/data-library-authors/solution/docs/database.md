# The database

`PRAGMA user_version` holds the schema version. `shelf/db.py` upgrades older databases step by step when
they are opened and refuses newer ones.

| Version | Since | What changed |
|---|---|---|
| 1 | 2019 | books, members, loans |
| 2 | 2022 | `books.copies`, and the table `log` with its triggers |
| 3 | 2026 | `authors` and `book_authors` instead of `books.author`, and the view `book_list` |

An upgrade runs in one transaction. Before it, the database is copied to `<database file>.v<old version>.bak`.
If the copy fails, nothing is upgraded.

- The number of a book is on the sticker on its back. A number is never given to another book, even after
  the first one was removed.
- Removing a book or a member removes their loans.
- `log` is read by the yearly report: every change of the title or the authors of a book is in it, one row
  for each book and field, with the old and the new value. Adding and removing books is not logged, and
  neither is saving the same value again.
- Several authors are separated by `;`. People type it with and without spaces.
  Names that differ only in capitals or spacing are one author.
- The database runs in WAL mode, because the desk and the back office use it at the same time. The newest
  changes can be in `shelf.db-wal` and not yet in `shelf.db`.
