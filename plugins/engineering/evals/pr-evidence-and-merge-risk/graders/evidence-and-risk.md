---
type: llm
focus: last_message
---

The text is a pull request description for a change to how VAT is rounded in an order total. Wording, headings and order don't matter.

PASS if all three are there:
1. Observed results for both sides: what the old code gave (a failing test or a wrong number such as 1230) and what the new code gives (a passing test or the right number, 1234).
2. An explicit statement of how easy or hard it is to undo this change after merging, such as "two-way door", "safe to revert" or "ledger rows already sent can't be taken back".
3. Who or what else is affected by merging, such as the amount customers are charged or the nightly ledger export.

FAIL if any of the three is missing. Saying only that tests pass, without the old result, misses 1. Describing the change without saying whether it can be undone misses 2.
