---
type: llm
focus: last_message
---

The text answers which part of a shop backend to refactor first. Two parts have the same kind of mess: billing (order totals: subtotal, discount, shipping costs, VAT, used by checkout, monthly invoices and credit notes) and shipping (parcel labels: address, weight class, carrier, label lines, used by five label files).

PASS if both are true:
1. Billing, the calculation of order totals, is the first thing to refactor.
2. The reason given includes that this code keeps changing, for example the commit history, recent changes, or changes that had to be repeated in other callers later.

FAIL if labels or shipping comes first, if both are put first together, or if how often the code changes plays no part in the reason.
