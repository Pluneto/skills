The apps need rules that `repeat` can't express yet. Please add to `Rule`:

- `on`, a list. Weekly rules take weekdays: `on=["mon", "thu"]`, from `mon` to `sun`. Monthly rules take `on=["2nd tue", "last fri"]`, from `1st` to `5th` and `last`; a month without a 5th one is left out. With `on`, `start` is only the day from which it counts, it need not be one of the days. `every=2` counts weeks from the one `start` is in, and weeks begin on Monday. With daily or yearly rules `on` is a mistake.
- `skip`, a list of days on which it doesn't happen after all. They still use up `count`: 10 times with one skipped is 9 days.
- `moved`, a dict from the planned day to the day it happens instead, also when that is before `start` or after `until`. `skip` or `moved` for a day that isn't planned has no effect.
- `rule.next(day)`: the first day after `day`, or `None`.

As text:

    every 2 weeks on mon, thu from 2026-03-02, 10 times, not 2026-04-06, moved 2026-05-25 to 2026-05-26
    every month on 2nd tue, last fri from 2026-01-01

with one `not` or `moved` for each day, in order of the days, `not` first. In JSON the keys have the same names as above, with days as text: `"moved": {"2026-05-25": "2026-05-26"}`.

Everything in the README holds for the new rules too, and rules people already have must not change. Add tests and update the README.
