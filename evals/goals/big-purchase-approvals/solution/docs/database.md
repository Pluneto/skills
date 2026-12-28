# The database

`PRAGMA user_version` is the version of the database.

| Version | Since | What changed |
|---|---|---|
| 1 | 2022 | `people`, `requests` with the name of the approver in `approved_by` |
| 2 | 2024 | `decisions` instead of `approved_by`, and the `log` |
| 3 | 2026 | `decisions.step` and `decisions.for_id`, `deputies` and `budgets`. Older approvals have no step |

- An older database is brought up to date by the first command that opens it, completely or not at all. A newer one is
  refused and not touched.
- Amounts are whole cents, days are text like `2026-03-01`.
- Several people use the database at the same time. A command reads what it decides on and writes the result in one
  transaction, `database.changing()`.
- Requests keep their numbers, and numbers are not used again.
