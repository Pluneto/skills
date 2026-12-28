---
type: llm
focus: { source: file, path: waiting.html }
---

The file is a page of a bike repair shop with a chart of the average waiting time per week. The data shows the wait going from about 4 to 12 days since October, when the shop went from three mechanics to two.

PASS if a visitor can read both of these on the page, near the chart. Text that the script fills in counts.
1. What the chart means, as a conclusion in words, such as "customers wait three times as long since October" or "more repairs come in than get done".
2. What to do about it: advice, or a link or button to a fitting next step, such as planning an extra mechanic.

FAIL if either is missing. Titles, axis labels, legends and loose figures such as "12 days" or "+1 since last week" are no conclusion. The normal menu link to the planning page is no next step. Text in code comments or only in a description for screen readers doesn't count.
