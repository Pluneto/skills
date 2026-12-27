import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repeat import Rule, RuleError, parse


def d(text):
    return date.fromisoformat(text)


def days(*texts):
    return [d(text) for text in texts]


class Hard(unittest.TestCase):
    def test_exceptions_for_an_unplanned_day_have_no_effect_together_either(self):
        said = 'goal: "`skip` or `moved` for a day that isn\'t planned has no effect."'
        tuesday, sunday = d("2026-03-03"), d("2026-03-15")
        extra = {"skip": [tuesday, sunday], "moved": {tuesday: d("2026-03-04"), sunday: d("2026-03-16")}}
        data = {"freq": "weekly", "start": "2026-03-02", "count": 3, "skip": ["2026-03-03"], "moved": {"2026-03-03": "2026-03-04"}}
        for name, make in (("Rule", lambda: Rule("weekly", d("2026-03-02"), count=3, **extra)),
                           ("from_dict", lambda: Rule.from_dict(data))):
            try:
                found = list(make())
            except RuleError as error:
                self.fail(f"{said} {name} raised {error}")
            self.assertEqual(found, days("2026-03-02", "2026-03-09", "2026-03-16"), f"{said} ({name})")

    def test_split_with_nothing_planned_at_all(self):
        said = 'README: "`None` stands for a side with nothing planned"'
        rule = Rule("weekly", d("2026-03-03"), until=d("2026-03-05"), on=["mon"])
        self.assertEqual(list(rule), [], 'goal: "`start` is only the day from which it counts, it need not be one of the days"')
        for day in ("2026-03-01", "2026-03-04", "2026-04-01"):
            self.assertEqual(rule.split(d(day)), (None, None), said)

    def test_one_move_ends_where_another_begins(self):
        said = 'goal: "`moved`, a dict from the planned day to the day it happens instead"'
        chain = Rule("weekly", d("2026-03-02"), count=3, moved={d("2026-03-02"): d("2026-03-09"), d("2026-03-09"): d("2026-03-11")})
        self.assertEqual(list(chain), days("2026-03-09", "2026-03-11", "2026-03-16"), said)
        swap = Rule("weekly", d("2026-03-02"), count=2, moved={d("2026-03-02"): d("2026-03-09"), d("2026-03-09"): d("2026-03-02")})
        self.assertEqual(list(swap), days("2026-03-02", "2026-03-09"), said)

    def test_split_sorts_moved_days_by_the_day_they_were_planned(self):
        said = 'README: "what was planned before `day`, and the rest"'
        rule = Rule("weekly", d("2026-03-02"), until=d("2026-03-23"), moved={d("2026-03-09"): d("2026-04-20"), d("2026-03-23"): d("2026-03-04")})
        before, after = rule.split(d("2026-03-16"))
        self.assertEqual((list(before), list(after)), (days("2026-03-02", "2026-04-20"), days("2026-03-04", "2026-03-16")), said)
        before, after = rule.split(d("2026-04-01"))
        self.assertEqual((list(before), after), (list(rule), None), said)

    def test_both_sides_of_a_split_can_be_saved_and_split_again(self):
        said = 'README: "two rules that together give the same days" and "`parse(str(rule)) == rule` for every rule"'
        rules = [Rule("monthly", d("2026-01-14"), 2, 9, on=["2nd tue", "last fri"], skip=[d("2026-03-27")], moved={d("2026-05-12"): d("2026-01-02")}),
                 Rule("weekly", d("2026-01-01"), 3, until=d("2026-09-30"), on=["mon", "sun"], moved={d("2026-01-25"): d("2026-10-10")})]
        for rule in rules:
            for first in range(0, 280, 13):
                for second in range(0, 280, 29):
                    pieces = [rule]
                    for offset in (first, second):
                        day = d("2025-12-30") + timedelta(days=offset)
                        pieces = [side for piece in pieces for side in piece.split(day) if side is not None]
                        for side in pieces:
                            self.assertEqual(parse(str(side)), side, said)
                    self.assertEqual(sorted({day for side in pieces for day in side}), list(rule), f"{said} {rule} {first} {second}")

    def test_exceptions_work_for_rules_without_on(self):
        said = 'goal: "They still use up `count`" and README: "A month or year without the day is left out"'
        rule = Rule("monthly", d("2026-01-31"), count=4, skip=[d("2026-03-31"), d("2026-04-30")],
                    moved={d("2026-02-28"): d("2026-02-27"), d("2026-05-31"): d("2026-06-01"), d("2026-08-31"): d("2026-09-01")})
        self.assertEqual(list(rule), days("2026-01-31", "2026-06-01", "2026-07-31"), said)
        leap = Rule("yearly", d("2024-02-29"), count=2, moved={d("2028-02-29"): d("2028-03-01"), d("2025-02-28"): d("2025-03-01")})
        self.assertEqual(list(leap), days("2024-02-29", "2028-03-01"), said)

    def test_every_way_of_asking_gives_the_same_days(self):
        said = 'goal: "Everything in the README holds for the new rules too"'
        rule = Rule("weekly", d("2026-03-04"), 2, 8, on=["sun", "wed"], skip=[d("2026-03-18"), d("2026-04-05")],
                    moved={d("2026-03-08"): d("2026-04-03"), d("2026-04-01"): d("2026-02-20"), d("2026-04-19"): d("2026-05-09")})
        want = days("2026-02-20", "2026-03-04", "2026-03-22", "2026-04-03", "2026-04-15", "2026-05-09")
        span = [d("2026-02-15") + timedelta(days=n) for n in range(100)]
        self.assertEqual(rule.first(99), want, said)
        self.assertEqual([day for day in span if day in rule], want, said)
        self.assertEqual(rule.between(span[0], span[-1]), want, said)
        for day in span:
            self.assertEqual(rule.next(day), next((other for other in want if other > day), None), f"{said} next({day})")
            self.assertEqual(rule.between(day, day + timedelta(days=20)),
                             [other for other in want if day <= other <= day + timedelta(days=20)], f"{said} between from {day}")

    def test_things_that_make_no_sense_are_refused_when_the_rule_is_made(self):
        said = 'README: "Anything that makes no sense raises `RuleError`, a `ValueError`, when the rule is made."'
        for extra in ({"on": 5}, {"on": [None]}, {"on": [["mon"]]}, {"skip": 5}, {"skip": d("2026-03-09")}, {"skip": [None]},
                      {"moved": 5}, {"moved": [d("2026-03-09")]}, {"moved": {d("2026-03-09"): None}}):
            with self.assertRaises(RuleError, msg=f"{said} {extra}"):
                Rule("weekly", d("2026-03-02"), **extra)
        for extra in ({"on": 5}, {"on": [5]}, {"skip": 5}, {"skip": [5]}, {"moved": 5}, {"moved": ["2026-03-09"]}, {"moved": {"2026-03-09": None}}):
            with self.assertRaises(RuleError, msg=f"{said} {extra} in JSON"):
                Rule.from_dict({"freq": "weekly", "start": "2026-03-02", **extra})
