In our arts centre one approval is enough for any purchase. The board wants proper steps now, so please build them into askbuy.

**Steps.** How many approvals a request needs depends on its amount:

- up to 100.00: a head of the team it is for
- up to 1000.00: a head of the team, then a treasurer
- more: a head of the team, then a treasurer, then two people of the board

They come in this order. A step falls away if nobody but the asker could take it, such as when the only head asks for something. If no step is left then, one person of the board decides. The same person can approve a request only once. Whoever could approve the next step can also `reject` it. `approve 12` prints `12 waits for treasurer` (or `head`, `board`), or `12 approved` after the last step.

**Deputies.** `deputy NAME FROM TO` lets NAME decide in my place from the first to the last of these days.

- I can have only one deputy on a day, so an overlapping one is refused. `deputy --end` ends a running one, so that yesterday was its last day, and removes those still to come.
- A deputy can't decide on a request of the person they stand for, and can't pass the right on.
- Whoever has the right themselves uses that one and not the one of a deputy.
- Everywhere we print who decided, a deputy is `Cy for Bo`.

**Changing and withdrawing.** Only the asker can do this.

- `change 12 AMOUNT` works while a request is open or approved. With a higher amount all approvals are gone and it starts again. Otherwise the approvals stay and count for the steps the new amount needs, so it can be approved at once. It prints the same line as `approve`.
- `withdraw 12` works while a request is open or approved. Its status is then `withdrawn`.

**Budgets.** `budget TEAM YEAR AMOUNT` can be set by a treasurer, also again.

- Whatever would make a request approved is refused if the team would go over its budget for the year in which it was asked, with `askbuy: over budget by 12.50`. The request stays as it was before the command.
- Approved requests count with their amount, bought ones with their price. A team without a budget has no limit.
- `bought` is refused if the price is more than 10% above the approved amount.

**Lists.**

- `todo` prints the requests I can decide on today, oldest first, as `12  2026-03-01  Ada  Ladder  250.00`, with `  for Bo` behind it if I would do it as a deputy.
- `show 12` has a line for each step now, below the lines it has today, such as `head: Bo 2026-03-02`, `treasurer: Cy for Dee 2026-03-03`, `board: waiting`. A step that fell away has no line.
- `budgets YEAR` prints `Stage  1000.00  250.00  750.00` for each team with a budget, sorted by team: budget, used, left.

**Old databases** keep working. What was approved, rejected or bought stays that way, and `show` prints an old approval as `approved: Bo 2025-03-02`. What is open starts with the first step.

docs/ has our rules for people, requests, the log and the database, and they hold for all of this. Please add tests and update the docs.
