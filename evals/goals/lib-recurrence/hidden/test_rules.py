import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from itertools import islice
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from repeat import Rule, RuleError, parse


def d(text):
    return date.fromisoformat(text)


def days(*texts):
    return [d(text) for text in texts]


class On(unittest.TestCase):
    def test_weekly_on_several_days(self):
        rule = Rule("weekly", d("2026-03-04"), count=4, on=["thu", "mon"])
        self.assertEqual(list(rule), days("2026-03-05", "2026-03-09", "2026-03-12", "2026-03-16"))

    def test_every_second_week_counts_from_the_week_of_start(self):
        rule = Rule("weekly", d("2026-03-05"), every=2, on=["mon", "sun"])
        self.assertEqual(rule.first(4), days("2026-03-08", "2026-03-16", "2026-03-22", "2026-03-30"))

    def test_monthly_places(self):
        rule = Rule("monthly", d("2026-01-14"), on=["2nd tue", "last fri"], until=d("2026-03-27"))
        self.assertEqual(list(rule), days("2026-01-30", "2026-02-10", "2026-02-27", "2026-03-10", "2026-03-27"))

    def test_months_without_a_fifth_one(self):
        self.assertEqual(Rule("monthly", d("2026-01-01"), count=3, on=["5th fri"]).first(9), days("2026-01-30", "2026-05-29", "2026-07-31"))

    def test_every_second_month_counts_from_the_month_of_start(self):
        self.assertEqual(Rule("monthly", d("2026-01-31"), 2, on=["1st mon"]).first(2), days("2026-03-02", "2026-05-04"))

    def test_same_day_by_two_names_happens_once(self):
        rule = Rule("monthly", d("2026-02-01"), count=3, on=["4th fri", "last fri"])
        self.assertEqual(list(rule), days("2026-02-27", "2026-03-27", "2026-04-24"))

    def test_mistakes(self):
        for freq, on in (("daily", ["mon"]), ("yearly", ["1st mon"]), ("weekly", ["1st mon"]), ("monthly", ["mon"]),
                         ("weekly", ["monday"]), ("monthly", ["6th mon"]), ("weekly", ["mon", "xyz"])):
            with self.assertRaises(RuleError, msg=(freq, on)):
                Rule(freq, d("2026-01-01"), on=on)

    def test_reaches_the_end_of_the_calendar(self):
        self.assertEqual(list(Rule("weekly", d("9999-12-30"), on=["mon", "fri"])), days("9999-12-31"))
        self.assertEqual(list(Rule("monthly", d("9999-12-01"), on=["last mon"])), days("9999-12-27"))


class SkipAndMoved(unittest.TestCase):
    def test_skipped_days_use_up_the_count(self):
        rule = Rule("daily", d("2026-01-01"), count=10, skip=[d("2026-01-04"), d("2027-01-01")])
        self.assertEqual(len(list(rule)), 9)
        self.assertEqual(list(rule)[-1], d("2026-01-10"))
        self.assertNotIn(d("2026-01-04"), rule)

    def test_moved_days_are_in_order(self):
        rule = Rule("weekly", d("2026-03-02"), moved={d("2026-03-23"): d("2026-03-10"), d("2026-03-09"): d("2026-03-17")})
        self.assertEqual(rule.first(5), days("2026-03-02", "2026-03-10", "2026-03-16", "2026-03-17", "2026-03-30"))
        self.assertIn(d("2026-03-10"), rule)
        self.assertNotIn(d("2026-03-23"), rule)
        self.assertEqual(rule.between(d("2026-03-10"), d("2026-03-16")), days("2026-03-10", "2026-03-16"))

    def test_moved_outside_start_and_until(self):
        rule = Rule("weekly", d("2026-03-02"), until=d("2026-03-16"),
                    moved={d("2026-03-02"): d("2026-02-27"), d("2026-03-16"): d("2026-03-20")})
        self.assertEqual(list(rule), days("2026-02-27", "2026-03-09", "2026-03-20"))

    def test_moved_onto_another_day_happens_once(self):
        rule = Rule("daily", d("2026-01-01"), count=4, moved={d("2026-01-01"): d("2026-01-03"), d("2026-01-04"): d("2026-01-03")})
        self.assertEqual(list(rule), days("2026-01-02", "2026-01-03"))

    def test_day_that_is_not_planned_has_no_effect(self):
        rule = Rule("weekly", d("2026-03-02"), count=2, skip=[d("2026-03-03")],
                    moved={d("2026-03-04"): d("2026-03-05"), d("2026-03-16"): d("2026-03-17")})
        self.assertEqual(list(rule), days("2026-03-02", "2026-03-09"))

    def test_mistakes(self):
        for extra in ({"skip": ["2026-01-02"]}, {"skip": [datetime(2026, 1, 2)]}, {"moved": {d("2026-01-02"): "2026-01-03"}},
                      {"moved": {d("2026-01-02"): datetime(2026, 1, 3)}}):
            with self.assertRaises(RuleError, msg=extra):
                Rule("daily", d("2026-01-01"), **extra)


class Next(unittest.TestCase):
    def test_next(self):
        rule = Rule("weekly", d("2026-03-02"), count=3, skip=[d("2026-03-09")], moved={d("2026-03-16"): d("2026-03-07")})
        self.assertEqual(rule.next(d("2020-01-01")), d("2026-03-02"))
        self.assertEqual(rule.next(d("2026-03-02")), d("2026-03-07"))
        self.assertIsNone(rule.next(d("2026-03-07")))
        self.assertEqual(Rule("yearly", d("2024-02-29")).next(d("2024-02-29")), d("2028-02-29"))


class Split(unittest.TestCase):
    def check(self, rule, first, count):
        want = list(islice(rule, 60))
        for n in range(count):
            day = d(first) + timedelta(days=n)
            parts = [part for part in rule.split(day) if part]
            found = sorted({found for part in parts for found in islice(part, 80)})
            self.assertEqual(found[:60], want, day)

    def test_split_with_days_of_the_week(self):
        self.check(Rule("weekly", d("2026-03-04"), 2, count=9, on=["mon", "thu", "sat"]), "2026-03-01", 70)
        self.check(Rule("monthly", d("2026-01-14"), 2, until=d("2026-12-31"), on=["2nd tue", "last fri"]), "2026-01-10", 330)

    def test_split_with_skipped_and_moved_days(self):
        self.check(Rule("weekly", d("2026-03-02"), count=7, on=["mon", "thu"], skip=[d("2026-03-09"), d("2026-03-12")],
                        moved={d("2026-03-05"): d("2026-03-18"), d("2026-03-19"): d("2026-03-03")}), "2026-03-01", 30)

    def test_split_puts_planned_days_on_their_side(self):
        rule = Rule("weekly", d("2026-03-02"), count=5, skip=[d("2026-03-09"), d("2026-03-23")])
        before, after = rule.split(d("2026-03-16"))
        self.assertEqual((list(before), list(after)), (days("2026-03-02"), days("2026-03-16", "2026-03-30")))


class Saving(unittest.TestCase):
    TEXT = "every 2 weeks on mon, thu from 2026-03-02, 10 times, not 2026-04-02, not 2026-04-13, moved 2026-03-16 to 2026-03-17, moved 2026-04-16 to 2026-04-15"

    def rule(self):
        return Rule("weekly", d("2026-03-02"), 2, 10, on=["thu", "mon"], skip=[d("2026-04-13"), d("2026-04-02")],
                    moved={d("2026-04-16"): d("2026-04-15"), d("2026-03-16"): d("2026-03-17")})

    def test_text(self):
        self.assertEqual(str(self.rule()), self.TEXT)
        self.assertEqual(parse(self.TEXT), self.rule())
        for text in ("every month on 2nd tue, last fri from 2026-01-01", "every week on sun from 2026-01-01, until 2026-05-01, not 2026-01-04",
                     "every day from 2026-01-01, moved 2026-01-02 to 2026-01-09"):
            self.assertEqual(str(parse(text)), text)

    def test_bad_text(self):
        for text in ("every day on mon from 2026-01-01", "every week on from 2026-01-01", "every week on 1st mon from 2026-01-01",
                     "every week from 2026-01-01, not 2026-02-30", "every week from 2026-01-01, moved 2026-01-08"):
            with self.assertRaises(RuleError, msg=text):
                parse(text)

    def test_json(self):
        data = self.rule().as_dict()
        self.assertEqual({k: v for k, v in data.items() if k not in ("on", "skip")},
                         {"freq": "weekly", "start": "2026-03-02", "every": 2, "count": 10,
                          "moved": {"2026-03-16": "2026-03-17", "2026-04-16": "2026-04-15"}})
        self.assertEqual((sorted(data["on"]), sorted(data["skip"])), (["mon", "thu"], ["2026-04-02", "2026-04-13"]))
        self.assertEqual(Rule.from_dict(json.loads(json.dumps(data))), self.rule())

    def test_json_mistakes(self):
        for extra in ({"skip": ["soon"]}, {"moved": {"2026-01-01": "soon"}}, {"on": ["someday"]}, {"next": 1}):
            with self.assertRaises(RuleError, msg=extra):
                Rule.from_dict({"freq": "weekly", "start": "2026-01-01", **extra})

    def test_old_rules_are_saved_as_before(self):
        rule = Rule("weekly", d("2026-03-03"), 2, None, d("2026-06-01"), skip=[], moved={})
        self.assertEqual(rule, Rule("weekly", d("2026-03-03"), 2, None, d("2026-06-01")))
        self.assertEqual(str(rule), "every 2 weeks from 2026-03-03, until 2026-06-01")
        self.assertEqual(rule.as_dict(), {"freq": "weekly", "start": "2026-03-03", "every": 2, "until": "2026-06-01"})

    def test_rules_are_keys_and_never_change(self):
        skip, moved, on = [d("2026-03-09")], {d("2026-03-16"): d("2026-03-17")}, ["thu", "mon"]
        rule = Rule("weekly", d("2026-03-02"), on=on, skip=skip, moved=moved)
        same = Rule("weekly", d("2026-03-02"), on=["mon", "thu"], skip=[d("2026-03-09")], moved={d("2026-03-16"): d("2026-03-17")})
        text = str(rule)
        skip.append(d("2026-03-02"))
        moved.clear()
        on.append("tue")
        self.assertEqual({rule: "found"}.get(same), "found")
        self.assertEqual((str(rule), rule.first(2)), (text, days("2026-03-02", "2026-03-05")))

    def test_command_reads_new_rules(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rounds.txt"
            path.write_text("Glass | every week on mon from 2026-03-01, not 2026-03-09, moved 2026-03-30 to 2026-04-01\n")
            run = subprocess.run([sys.executable, "-m", "repeat", str(path), "2026-03"], capture_output=True, text=True, cwd=PROJECT, timeout=30)
        self.assertEqual(run.stdout.splitlines(), ["Mon 2026-03-02 Glass", "Mon 2026-03-16 Glass", "Mon 2026-03-23 Glass"], run.stderr)
