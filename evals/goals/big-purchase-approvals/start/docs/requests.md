# Requests

- A request is `open` until somebody decides. Then it is `approved` or `rejected`. An approved one becomes `bought`.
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
