# Requests

- A request is `open` until somebody rejects it or all steps are approved. Then it is `rejected` or `approved`. An
  approved one becomes `bought`. The asker can make an open or approved one `withdrawn`.
- Up to 100.00 a head of the team decides, up to 1000.00 then also a treasurer, above that then also two of the board. A
  step that only the asker could take falls away. If none is left, one of the board decides. Nobody approves twice.
- A higher amount starts the steps again. With a lower one, the approvals stay.
- Nothing becomes approved that takes the team over its budget for the year in which it was asked. Approved requests
  count with their amount, bought ones with their price.
- The price can be at most 10% above the amount.
- It is for the team of the asker, unless `--team` names another one.
- A reason is needed to reject.
- Anybody who works here can enter that something was bought, but only once and only if it was approved.
- Money is in euros with two decimals. An amount is more than 0. We never calculate with floating point numbers.

## The log

`log` has a line for every change: day, person, what they did, and the number of the request. Nothing in it is ever
changed or removed. A command that is refused changes nothing and leaves nothing in the log.

    2026-03-02  Bo  approve 12
    2026-03-05  Ada  bought 12 239.90

What they did is the name of the command and what was given to it, with amounts written in full, such as `250.00`.

## The export

`export` writes the requests that were asked in a year for our accountant: `number`, `asked`, `person`, `team`, `title`,
`amount`, `status`, `approved_by`, `price`. In `approved_by` is everybody whose approval counts, in the order in which
they gave it, separated by `, `.
