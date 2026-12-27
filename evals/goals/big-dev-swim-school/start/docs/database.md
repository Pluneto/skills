# The database

- One SQLite file. `PRAGMA user_version` says which version of the tables it has. `database.py` brings an older file up
  to date when the server starts, one step per version. We never change a step that was released; new needs are a new
  step.
- The bookkeeper reads the table `ledger` with a spreadsheet: `family_id`, `at`, `kind`, `cents`, `text`. These columns
  keep their name and meaning.
- Version 1 had no way to leave a course. Enrolments from then have an empty `status` and are active.
- The office used to squeeze an extra child into a full course by hand. So there are courses with more children than
  places. Those children stay, and `free` is then 0.
