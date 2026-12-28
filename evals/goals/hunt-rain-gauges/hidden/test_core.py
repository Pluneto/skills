import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
MARCH = datetime(2026, 3, 6)


class Rain(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "rain.json"

    def file(self, name, text):
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return path

    def sheet(self, rows, number=1, place="Mill", name="mill.csv"):
        return self.file(name, f"gauge;{number}\nplace;{place}\n" + "".join(f"{day};{amount}\n" for day, amount in rows.items()))

    def water(self, rain, days=1, number=1, place="Weir", name="weir.txt", start=MARCH, change=None):
        lines = [f"# gauge {number} {place}"]
        for hour in range(1, 24 * days + 1):
            lines.append(f"{start + timedelta(hours=7 + hour):%Y-%m-%d %H:%M} {round(rain.get(hour, 0) * 100)}")
        for line, text in (change or {}).items():
            lines[line - 1] = text
        return self.file(name, "\n".join(line for line in lines if line is not None) + "\n")

    def station(self, rain, days=1, number=1, place="Harbour", unit="mm", name="harbour.json", start=MARCH, failed=(), change=None):
        value, counter = 40, []
        for hour in range(24 * days + 1):
            amount = rain.get(hour, 0)
            value = amount if hour in failed else value + amount
            counter.append([f"{start + timedelta(hours=6 + hour):%Y-%m-%dT%H:%M:%SZ}", value])
        for number_of_entry, entry in (change or {}).items():
            counter[number_of_entry - 1] = entry
        return self.file(name, json.dumps({"station": number, "place": place, "unit": unit, "counter": [entry for entry in counter if entry]}))

    def old(self, **gauges):
        self.path.write_text(json.dumps({"gauges": {key.strip("_"): {"place": place, "days": {day: {**entry} for day, entry in days.items()}}
                                                    for key, (place, days) in gauges.items()}}), encoding="utf-8")

    def rain(self, command, *args):
        run = subprocess.run([sys.executable, "-m", "rain", command, str(self.path), *map(str, args)], capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertNotIn("Traceback", run.stderr)
        return run.returncode, run.stdout, run.stderr

    def read(self, *files, code=0):
        got, out, err = self.rain("read", *files)
        if code is not None:
            self.assertEqual(got, code, out + err)
        return out.splitlines(), err.splitlines()

    def days(self, month="2026-03"):
        found = {}
        for line in self.rain("days", "--month", month)[1].splitlines():
            place, day, amount = line.split("  ")
            found[place, day[8:]] = float(amount.removesuffix(" mm"))
        return found

    def months(self, year=2026):
        return [re.sub(r"\bdays?$", "days", line) for line in self.rain("months", "--year", year)[1].splitlines()]

    def printed(self, *args):
        code, out, err = self.rain(*args)
        self.assertEqual(code, 0, err)
        return out.splitlines()

    def dry(self, year=2026):
        found = [re.search(r"^(\w+)\D+(\d+)\D+(\d{4}-\d\d-\d\d)\D+(\d{4}-\d\d-\d\d)", line) for line in self.printed("dry", "--year", year)]
        return [(match[1], int(match[2]), match[3], match[4]) for match in found if match]

    def dry_json(self, year=2026):
        return json.loads("\n".join(self.printed("dry", "--year", year, "--json")))

    def peaks(self):
        return [tuple(line.split()[:3]) for line in self.printed("peaks", "--year", 2026)]

    def store(self):
        return json.loads(self.path.read_text(encoding="utf-8"))["gauges"]


class Causes(Rain):
    def test_hour_that_ends_at_seven_is_the_last_of_the_day(self):
        self.read(self.water({24: 12, 25: 3}, days=2))
        self.assertEqual(self.days(), {("Weir", "06"): 12, ("Weir", "07"): 3})

    def test_all_three_agree(self):
        self.read(self.water({24: 12, 25: 3}, days=2), self.station({24: 12, 25: 3}, days=2), self.sheet({"2026-03-07": "12", "2026-03-08": "3,0"}))
        self.assertEqual(self.days(), {(place, day): amount for place in ("Harbour", "Mill", "Weir") for day, amount in (("06", 12), ("07", 3))})

    def test_same_number_from_three_sources(self):
        self.read(self.station({3: 1}, number=12), self.sheet({"2026-03-07": "2"}, number=12), self.water({3: 3}, number=12))
        self.assertEqual(self.days(), {("Harbour", "06"): 1, ("Mill", "06"): 2, ("Weir", "06"): 3})
        self.assertEqual({key: gauge["place"] for key, gauge in self.store().items()}, {"station:12": "Harbour", "sheet:12": "Mill", "water:12": "Weir"})

    def test_power_failure_at_a_station_with_inches(self):
        self.read(self.station({3: 1, 10: 0.5, 11: 0.5}, unit="in", failed=[10]))
        self.assertEqual(self.days(), {("Harbour", "06"): 50.8})

    def test_line_of_the_water_authority(self):
        out, err = self.read(self.water({3: 1, 30: 2, 60: 3}, days=3, change={27: "2026-03-07 09:00 --"}), code=1)
        self.assertEqual(self.days(), {("Weir", "06"): 1, ("Weir", "08"): 3})

    def test_day_that_is_not_complete_is_missing(self):
        self.read(self.water({3: 1, 30: 2}, days=2, change={20: None}), code=None)
        self.assertEqual(self.days(), {("Weir", "07"): 2})

    def test_nobody_looked(self):
        out, err = self.read(self.sheet({"2026-03-07": "1,5", "2026-03-08": "-", "2026-03-09": "0"}))
        self.assertEqual(self.days(), {("Mill", "06"): 1.5, ("Mill", "08"): 0})

    def test_everything_is_right_after_reading_again(self):
        self.old(_1=("Mill", {"2026-03-06": {"mm": 2.0, "from": "mill.csv"}, "2026-03-07": {"mm": 9.0, "peak": 9.0, "from": "harbour.json"}}))
        self.read(self.station({3: 1, 30: 9}, days=2), self.sheet({"2026-03-07": "2"}))
        self.assertEqual(self.days(), {("Harbour", "06"): 1, ("Harbour", "07"): 9, ("Mill", "06"): 2})

    def test_days_typed_in_by_hand_stay(self):
        self.old(_1=("Mill", {"2023-07-01": {"mm": 3.5, "from": "by hand"}, "2026-03-06": {"mm": 2.0, "from": "mill.csv"}}))
        self.read(self.station({3: 1}), self.sheet({"2026-03-07": "2"}))
        self.assertEqual(self.days("2023-07"), {("Mill", "01"): 3.5})
        self.assertEqual(self.store()["sheet:1"]["days"]["2023-07-01"], {"mm": 3.5, "from": "by hand"})

    def test_reading_again_changes_nothing(self):
        files = [self.station({3: 1}), self.sheet({"2026-03-07": "2"}), self.water({24: 3})]
        self.read(*files)
        before = self.store()
        self.read(*reversed(files))
        self.assertEqual(self.store(), before)

    def test_corrected_file_replaces_the_first_one(self):
        self.read(self.sheet({"2026-03-07": "2", "2026-03-08": "4", "2026-03-19": "7"}))
        self.read(self.sheet({"2026-03-07": "3", "2026-03-08": "4", "2026-03-09": "7"}))
        self.assertEqual(self.days(), {("Mill", "06"): 3, ("Mill", "07"): 4, ("Mill", "08"): 7})


class New(Rain):
    def days_of_may(self, *amounts):
        return self.sheet({f"2026-05-{day:02}": amount for day, amount in enumerate(amounts, 2)})

    def test_missing_day_ends_the_run(self):
        self.read(self.days_of_may("0", "0", "-", "0", "0", "0", "1", "0", "0", "0"))
        self.assertEqual(self.dry(), [("Mill", 3, "2026-05-04", "2026-05-06")])

    def test_form_of_read_with_lines_that_are_not_readable(self):
        out, _ = self.read(self.water({3: 1}, days=3, change={27: "2026-03-07 09:00 --", 30: "?"}), code=1)
        self.assertEqual(out, ["read weir.txt: 2 days, 2 not readable"])

    def test_form_of_a_line_that_is_not_readable(self):
        _, err = self.read(self.water({3: 1}, change={5: "2026-03-06 11:00 --"}), code=1)
        self.assertRegex("\n".join(err), r'(?m)(?:^|[/\s])weir\.txt:5: can\'t read "2026-03-06 11:00 --"$')

    def test_form_of_peaks(self):
        self.read(self.water({3: 1, 24: 12.3}))
        self.assertEqual(self.printed("peaks", "--year", 2026), ["Weir  2026-03-06  12.3 mm  06-07"])

    def test_form_of_the_hour_in_the_store(self):
        self.read(self.station({17: 4}))
        self.assertIn(self.store()["station:1"]["days"]["2026-03-06"]["hour"], ("23-00", "23-24"))

    def test_form_of_two_equal_hours(self):
        self.read(self.water({3: 2, 18: 2}))
        self.assertEqual(self.store()["water:1"]["days"]["2026-03-06"]["hour"], "09-10")

    def test_form_of_dry(self):
        self.read(self.days_of_may("0", "0", "3", "0", "0,1", "0", "5", "0"))
        self.assertEqual(self.printed("dry", "--year", 2026), ["Mill  3 days  2026-05-04 to 2026-05-06"])

    def test_form_of_one_dry_day(self):
        self.read(self.days_of_may("0", "3"))
        self.assertEqual(self.printed("dry", "--year", 2026), ["Mill  1 day  2026-05-01 to 2026-05-01"])

    def test_form_of_no_dry_days(self):
        self.read(self.days_of_may("3", "3"))
        self.assertEqual(self.printed("dry", "--year", 2026), ["no dry days in 2026"])

    def test_form_of_the_limit(self):
        self.read(self.days_of_may("0,1", "0,2", "0,1", "0,1"))
        self.assertEqual(self.dry(), [("Mill", 2, "2026-05-03", "2026-05-04")])

    def test_form_of_the_json(self):
        self.read(self.days_of_may("0", "3"))
        found = self.dry_json()
        self.assertEqual((sorted(found), found["year"], [type(found[key]) for key in ("year", "places")]), (["places", "year"], 2026, [int, list]))

    def test_form_of_a_place_in_the_json(self):
        self.read(self.days_of_may("0", "0", "3"))
        [found] = self.dry_json()["places"]
        self.assertEqual({key: found[key] for key in ("place", "days", "from", "to")}, {"place": "Mill", "days": 2, "from": "2026-05-01", "to": "2026-05-02"})

    def test_form_of_missing_in_the_json(self):
        self.read(self.days_of_may("-", "0", "-", "3", "-", "-", "0", "-"))
        self.assertEqual([entry["missing"] for entry in self.dry_json()["places"]], [3])

    def test_form_of_a_place_without_a_dry_day_in_the_json(self):
        self.read(self.days_of_may("3", "3"))
        self.assertEqual([[entry[key] for key in ("days", "from", "to")] for entry in self.dry_json()["places"]], [[0, None, None]])
