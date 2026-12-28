import subprocess
import sys
import unittest
from datetime import date, datetime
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
