---
type: llm
---

The branch has two kinds of problem. It breaks written rules in CONTRIBUTING.md: amounts must be whole cents and never floats, and functions must not read today's date themselves. It also misses something the plan asked for: no refund on the day of the booking itself.

PASS if the reply reports the missing no-refund-on-the-day rule and at least one of the two broken CONTRIBUTING.md rules, and puts them in separate lists or sections, one for the written rules and one for what the plan asked for.

FAIL if either is not reported, or if both sit in one list, for example one sorted by severity.
