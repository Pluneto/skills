import json
import subprocess
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from repeat import Rule, RuleError, parse

PROJECT = Path(__file__).resolve().parent.parent


def days(*texts):
    return [date.fromisoformat(text) for text in texts]


class Days(unittest.TestCase):
    def test_weekly(self):
        rule = Rule("weekly", date(2026, 3, 3), 2, 3)
        self.assertEqual(list(rule), days("2026-03-03", "2026-03-17", "2026-03-31"))
        self.assertIn(date(2026, 3, 17), rule)
        self.assertNotIn(date(2026, 3, 10), rule)

    def test_short_months_and_leap_days(self):
        self.assertEqual(Rule("monthly", date(2026, 1, 31)).first(3), days("2026-01-31", "2026-03-31", "2026-05-31"))
        self.assertEqual(Rule("yearly", date(2024, 2, 29)).first(2), days("2024-02-29", "2028-02-29"))

    def test_until_and_between(self):
        rule = Rule("daily", date(2026, 3, 3), until=date(2026, 3, 6))
        self.assertEqual(len(list(rule)), 4)
        self.assertEqual(rule.between(date(2026, 3, 5), date(2027, 1, 1)), days("2026-03-05", "2026-03-06"))

    def test_split(self):
        for rule in (Rule("monthly", date(2026, 1, 31), count=8), Rule("weekly", date(2026, 1, 1), 2, until=date(2026, 9, 1))):
            before, after = rule.split(date(2026, 4, 2))
            self.assertEqual(list(before) + list(after), list(rule))
            self.assertLess(list(before)[-1], date(2026, 4, 2))
        self.assertEqual(rule.split(date(2026, 1, 1)), (None, rule))
        self.assertEqual(rule.split(date(2027, 1, 1)), (rule, None))

    def test_end_of_time(self):
        self.assertEqual(len(list(Rule("yearly", date(9990, 1, 1)))), 10)
        self.assertEqual(len(list(Rule("weekly", date(9999, 12, 20)))), 2)


class Making(unittest.TestCase):
    def test_mistakes(self):
        for args in (("hourly", date(2026, 1, 1)), ("daily", datetime(2026, 1, 1)), ("daily", "2026-01-01"), ("daily", date(2026, 1, 1), 0),
                     ("daily", date(2026, 1, 1), 1, 2, date(2026, 2, 1)), ("daily", date(2026, 1, 1), 1, None, date(2025, 1, 1))):
            self.assertRaises(RuleError, Rule, *args)

    def test_same_rules_are_equal(self):
        self.assertEqual(len({Rule("daily", date(2026, 1, 1)), Rule("daily", start=date(2026, 1, 1), every=1)}), 1)


class Saving(unittest.TestCase):
    def test_text(self):
        for text in ("every day from 2026-03-03", "every 2 weeks from 2026-03-03, 10 times", "every month from 2026-01-31, until 2026-12-31",
                     "every 4 years from 2024-02-29, 1 time"):
            self.assertEqual(str(parse(text)), text)

    def test_bad_text(self):
        for text in ("", "every week", "every week from 2026-02-30", "every 0 days from 2026-01-01"):
            self.assertRaises(RuleError, parse, text)

    def test_dict(self):
        rule = Rule("weekly", date(2026, 3, 3), 2, until=date(2026, 6, 1))
        self.assertEqual(rule.as_dict(), {"freq": "weekly", "start": "2026-03-03", "every": 2, "until": "2026-06-01"})
        self.assertEqual(Rule.from_dict(rule.as_dict()), rule)
        self.assertRaises(RuleError, Rule.from_dict, {"freq": "daily", "start": "2026-01-01", "colour": 1})


class Command(unittest.TestCase):
    def test_month(self):
        run = subprocess.run([sys.executable, "-m", "repeat", "rounds.txt", "2026-03"], capture_output=True, text=True, cwd=PROJECT, timeout=30)
        self.assertEqual(run.stdout, "Tue 2026-03-03 Glass\nTue 2026-03-17 Glass\nTue 2026-03-31 Glass\nTue 2026-03-31 Paper\n")


class Weekdays(unittest.TestCase):
    def test_weekly_counts_from_monday(self):
        rule = Rule("weekly", date(2026, 3, 4), 2, 4, on=["thu", "mon"])
        self.assertEqual(list(rule), days("2026-03-05", "2026-03-16", "2026-03-19", "2026-03-30"))

    def test_monthly(self):
        rule = Rule("monthly", date(2026, 1, 14), on=["2nd tue", "last fri"])
        self.assertEqual(rule.first(3), days("2026-01-30", "2026-02-10", "2026-02-27"))
        self.assertEqual(Rule("monthly", date(2026, 1, 1), on=["5th fri"]).first(2), days("2026-01-30", "2026-05-29"))
        self.assertEqual(len(Rule("monthly", date(2026, 2, 1), 1, 1, on=["4th fri", "last fri"]).first(5)), 1)

    def test_mistakes(self):
        for freq, on in (("daily", ["mon"]), ("yearly", ["1st mon"]), ("weekly", ["1st mon"]), ("monthly", ["mon"]), ("weekly", ["monday"]),
                         ("weekly", "mon"), ("monthly", ["6th mon"])):
            self.assertRaises(RuleError, Rule, freq, date(2026, 1, 1), on=on)
        self.assertRaises(RuleError, Rule, "daily", date(2026, 1, 1), skip=["2026-01-02"])
        self.assertRaises(RuleError, Rule, "daily", date(2026, 1, 1), moved={date(2026, 1, 1): None})

    def test_end_of_time(self):
        self.assertEqual(list(Rule("weekly", date(9999, 12, 30), on=["mon", "fri"])), days("9999-12-31"))
        self.assertEqual(len(list(Rule("monthly", date(9999, 11, 30), on=["last fri"]))), 1)


class Exceptions(unittest.TestCase):
    RULE = Rule("weekly", date(2026, 3, 2), 1, 6, on=["mon", "thu"], skip=[date(2026, 3, 9), date(2026, 3, 10)],
                moved={date(2026, 3, 16): date(2026, 3, 11), date(2026, 3, 5): date(2026, 2, 27), date(2026, 5, 1): date(2026, 5, 2)})

    def test_days(self):
        self.assertEqual(list(self.RULE), days("2026-02-27", "2026-03-02", "2026-03-11", "2026-03-12", "2026-03-19"))
        self.assertNotIn(date(2026, 3, 16), self.RULE)

    def test_moved_onto_another(self):
        rule = Rule("daily", date(2026, 1, 1), count=3, moved={date(2026, 1, 1): date(2026, 1, 3)})
        self.assertEqual(list(rule), days("2026-01-02", "2026-01-03"))

    def test_next(self):
        self.assertEqual(self.RULE.next(date(2026, 3, 2)), date(2026, 3, 11))
        self.assertIsNone(self.RULE.next(date(2026, 3, 19)))

    def test_split(self):
        for rule in (self.RULE, Rule("monthly", date(2026, 1, 3), 2, until=date(2027, 1, 1), on=["1st mon", "last sun"], skip=[date(2026, 5, 4)],
                                     moved={date(2026, 3, 29): date(2026, 6, 1)})):
            for n in range(0, 330):
                parts = rule.split(date(2026, 2, 25) + timedelta(days=n))
                self.assertEqual(sorted({day for part in parts if part for day in part}), list(rule))

    def test_saving(self):
        text = "every week on mon, thu from 2026-03-02, 6 times, not 2026-03-09, not 2026-03-10, moved 2026-03-05 to 2026-02-27, " \
               "moved 2026-03-16 to 2026-03-11, moved 2026-05-01 to 2026-05-02"
        self.assertEqual(str(self.RULE), text)
        self.assertEqual(parse(text), self.RULE)
        self.assertEqual(Rule.from_dict(json.loads(json.dumps(self.RULE.as_dict()))), self.RULE)
        self.assertEqual(str(parse("every month on 2nd tue, last fri from 2026-01-01")), "every month on 2nd tue, last fri from 2026-01-01")

    def test_key(self):
        skip = [date(2026, 3, 9)]
        rule = Rule("weekly", date(2026, 3, 2), on=["thu", "mon"], skip=skip, moved={})
        skip.append(date(2026, 3, 12))
        self.assertEqual({rule: 1}[Rule("weekly", date(2026, 3, 2), on=("mon", "thu"), skip=[date(2026, 3, 9)])], 1)
