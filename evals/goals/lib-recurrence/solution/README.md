# repeat

A small library for things that happen again and again: bin days, street cleaning, club nights. Several apps in the town hall use it, and rules are saved in their databases as text or JSON.

    from datetime import date
    from repeat import Rule, parse

    rule = Rule("weekly", date(2026, 3, 3), every=2, count=10)
    rule.first(3)                                     # [2026-03-03, 2026-03-17, 2026-03-31]
    str(rule)                                         # 'every 2 weeks from 2026-03-03, 10 times'
    parse("every month from 2026-01-31, until 2026-12-31")

Tests: `python3 -m unittest`. `python3 -m repeat rounds.txt 2026-03` prints the days of a month for a file with lines such as `Glass | every 2 weeks from 2026-03-03`.

    Rule("monthly", date(2026, 1, 1), on=["2nd tue", "last fri"], skip=[date(2026, 5, 12)])
    parse("every 2 weeks on mon, thu from 2026-03-02, 10 times, not 2026-04-06, moved 2026-05-25 to 2026-05-26")

## Rule(freq, start, every=1, count=None, until=None, on=(), skip=(), moved=())

- `freq` is `daily`, `weekly`, `monthly` or `yearly`. `every=2` takes every second day, week, month or year, counted from `start`.
- `count` is how many times it happens, `until` the last day it can happen. Without either it goes on for ever. Both together are a mistake.
- A month or year without the day is left out: from 31 January, monthly happens in March next.
- `on` lists the weekdays of a weekly rule, `mon` to `sun`, or those of a monthly rule, such as `2nd tue`, from `1st` to `5th` and `last`. A month without a 5th one is left out. `start` is then only the day from which it counts. Weeks begin on Monday, and `every=2` counts from the week that `start` is in.
- `skip` lists days on which it doesn't happen. They still use up `count`.
- `moved` maps planned days to the days it happens instead, which may be before `start` or after `until`. `skip` and `moved` do nothing for days that aren't planned.
- Anything that makes no sense raises `RuleError`, a `ValueError`, when the rule is made.

| | |
|---|---|
| `for day in rule` | all days in order, each day once; may never end |
| `day in rule` | whether it happens on that day |
| `rule.first(n)` | the first `n` days, or all if there are fewer |
| `rule.between(first, last)` | the days from `first` to `last`, both included |
| `rule.next(day)` | the first day after `day`, or `None` |
| `rule.split(day)` | two rules that together give the same days: what was planned before `day`, and the rest. `None` stands for a side with nothing planned |
| `str(rule)`, `parse(text)` | the rule as text and back; `parse(str(rule)) == rule` for every rule |
| `rule.as_dict()`, `Rule.from_dict(data)` | the same for JSON |

## Promises to the apps

- Rules never change after they are made. Apps compare them and use them as dictionary keys. Two rules that say the same are equal.
- Apps pass arguments by position as well as by name.
- Text and JSON of a rule that worked before stay exactly the same, letter for letter: apps look rules up by their text.
- JSON leaves out everything that has its default value. Older versions, which are still in use, refuse keys they don't know.
