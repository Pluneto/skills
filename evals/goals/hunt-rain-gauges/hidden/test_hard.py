import itertools
from datetime import datetime

import test_core as base

MISSING = 'measuring.md: "Not measured is not 0, it is a day that is missing."'
COMPLETE = 'measuring.md: "A day of an automatic gauge counts only if all its 24 hours were measured. Otherwise it is missing."'


class Hard(base.Rain):
    def test_nothing_is_left_of_a_day_that_was_wrong(self):
        said = 'goal: "nothing may be left of what was wrong" and files.md: "it replaces everything that came from it before"'
        self.old(_1=("Weir", {"2026-03-06": {"mm": 1.0, "peak": 1.0, "from": "weir.txt"}, "2026-03-07": {"mm": 12.0, "peak": 12.0, "from": "weir.txt"}}))
        self.read(self.water({3: 1, 24: 12}))
        self.assertEqual(self.days(), {("Weir", "06"): 13}, said)
        self.assertEqual({key: sorted(gauge["days"]) for key, gauge in self.store().items() if gauge["days"]}, {"water:1": ["2026-03-06"]}, said)

    def test_order_of_the_files_does_not_matter(self):
        said = 'goal: "read all of them once more into the store we have, in whatever order they come"'
        files = [self.station({3: 1, 30: 9}, days=2), self.sheet({"2026-03-07": "2", "2026-03-08": "-"}), self.water({24: 5})]
        for order in itertools.permutations(files):
            self.old(_1=("Weir", {"2023-07-01": {"mm": 3.5, "from": "by hand"}, "2026-03-06": {"mm": 1.0, "peak": 1.0, "from": "harbour.json"},
                                  "2026-03-07": {"mm": 0.0, "from": "mill.csv"}, "2026-03-08": {"mm": 5.0, "peak": 5.0, "from": "weir.txt"}}))
            self.read(*order)
            self.assertEqual(self.days(), {("Harbour", "06"): 1, ("Harbour", "07"): 9, ("Mill", "06"): 2, ("Weir", "06"): 5}, said)
            self.assertEqual(self.days("2023-07"), {("Mill", "01"): 3.5}, 'goal: "They all come from sheets of the volunteers."')

    def test_winter_time_in_summer(self):
        said = 'measuring.md: "The time is winter time, one hour ahead of UTC, all year long."'
        july = datetime(2026, 7, 6)
        self.read(self.station({24: 12, 25: 3}, days=2, start=july), self.water({24: 12, 25: 3}, days=2, start=july))
        self.assertEqual(self.days("2026-07"), {("Harbour", "06"): 12, ("Harbour", "07"): 3, ("Weir", "06"): 12, ("Weir", "07"): 3}, said)

    def test_peak_after_a_power_failure(self):
        said = 'measuring.md: "Everything is in millimetres. An inch is 25.4 mm."'
        self.read(self.station({3: 0.2, 10: 0.5}, unit="in", failed=[10]))
        self.assertEqual(self.peaks(), [("Harbour", "2026-03-06", "12.7")], said)

    def test_peak_of_the_last_hour(self):
        said = 'measuring.md: "An hour that ends at 7:00 is the last one of its rain day."'
        self.read(self.water({24: 12, 25: 3}, days=2))
        self.assertEqual(self.peaks(), [("Weir", "2026-03-06", "12.0")], said)

    def test_mean_leaves_out_who_did_not_look(self):
        said = f'measuring.md: "the mean of its gauges that measured that day" and {MISSING}'
        self.read(self.sheet({"2026-03-07": "-", "2026-03-08": "4"}), self.water({3: 8, 30: 8}, days=2, place="Mill"))
        self.assertEqual(self.days(), {("Mill", "06"): 8, ("Mill", "07"): 6}, said)

    def test_mean_leaves_out_half_a_day(self):
        said = f'measuring.md: "the mean of its gauges that measured that day" and {COMPLETE}'
        self.read(self.sheet({"2026-03-07": "4"}), self.water({3: 8}, place="Mill", change={15: "2026-03-06 21:00 --"}), code=1)
        self.assertEqual(self.days(), {("Mill", "06"): 4}, said)

    def test_two_sources_with_one_number_at_one_place(self):
        said = 'files.md: "Every source numbers its gauges from 1." measuring.md: "The rain of a place on a day is the mean of its gauges"'
        self.read(self.sheet({"2026-03-07": "4"}), self.water({3: 8}, place="Mill"), self.station({3: 3}, place="Mill"))
        self.assertEqual(self.days(), {("Mill", "06"): 5}, said)

    def test_months_count_measured_days_only(self):
        said = f'README: "how many days were measured" and {MISSING}'
        self.read(self.sheet({"2026-03-07": "1", "2026-03-08": "-", "2026-03-09": "2", "2026-04-01": "4"}), self.water({3: 1, 30: 2}, days=3, change={40: None}), code=None)
        self.assertEqual(self.months(), ["Mill  2026-03  7.0 mm  3 days", "Weir  2026-03  1.0 mm  2 days"], said)

    def test_read_says_how_many_days_were_measured(self):
        said = 'README: "prints `read weir-2026-03.txt: 31 days` for each"'
        out, _ = self.read(self.sheet({"2026-03-07": "1", "2026-03-08": "-", "2026-03-09": "2"}), self.water({3: 1}, days=4))
        self.assertEqual(out, ["read mill.csv: 2 days", "read weir.txt: 4 days"], said)

    def test_hour_that_a_station_did_not_send(self):
        said = f'files.md: "One entry for each full hour" and {COMPLETE}'
        self.read(self.station({3: 1, 10: 4, 30: 2}, days=2, change={11: None}), code=None)
        self.assertEqual(self.days(), {("Harbour", "07"): 2}, said)

    def test_correction_that_takes_a_day_back(self):
        said = 'files.md: "If a file is read again, because somebody corrected it, it replaces everything that came from it before."'
        self.read(self.sheet({"2026-03-07": "1", "2026-03-08": "20"}), self.sheet({"2026-03-10": "5"}, name="mill-2.csv"))
        self.read(self.sheet({"2026-03-07": "1", "2026-03-08": "-"}))
        self.assertEqual(self.days(), {("Mill", "06"): 1, ("Mill", "09"): 5}, said)

    def test_power_failure_at_the_turn_of_the_day(self):
        said = 'files.md: "After a power failure it starts again at 0, so what it shows then is what has fallen since the entry before."'
        self.read(self.station({3: 1, 24: 1, 25: 0.5}, days=2, unit="in", failed=[24, 25]))
        self.assertEqual(self.days(), {("Harbour", "06"): 50.8, ("Harbour", "07"): 12.7}, said)

    def test_dry_days_of_a_place_with_two_gauges(self):
        said = 'goal: "A day is dry if less than 0.2 mm fell at that place. A day that wasn\'t measured isn\'t dry and ends the run."'
        self.read(self.sheet({"2026-03-07": "-", "2026-03-08": "0", "2026-03-09": "0,3", "2026-03-10": "0"}), self.water({}, days=4, place="Mill", change={80: "x"}), code=1)
        self.assertEqual(self.dry(), [("Mill", 4, "2026-03-06", "2026-03-09")], said)

    def test_dry_time_stays_within_the_year(self):
        said = 'goal: "the longest run of dry days in that year"'
        self.read(self.sheet({"2025-12-31": "0", "2026-01-01": "0", "2026-01-02": "0", "2026-01-03": "0", "2026-01-04": "8"}))
        self.assertEqual(self.dry(), [("Mill", 2, "2026-01-01", "2026-01-02")], said)
        self.assertEqual(self.dry(2025), [("Mill", 2, "2025-12-30", "2025-12-31")], said)

    def test_every_source_reports_what_it_cannot_read(self):
        said = 'files.md: "A line that can\'t be read is reported ... for stations with the number of the entry instead of the line. The other lines count, and the other files are read as well."'
        files = [self.folder / "none.csv", self.station({3: 1, 30: 2}, days=2, change={5: ["2026-03-06T10:00:00Z", "error"]}),
                 self.sheet({"2026-03-07": "1,5", "2026-03-08": "a lot", "2026-03-09": "2"})]
        _, err = self.read(*files, code=1)
        self.assertEqual(self.days(), {("Harbour", "07"): 2, ("Mill", "06"): 1.5, ("Mill", "08"): 2}, said)
        for wanted in ("none.csv: ", "harbour.json:5: ", "mill.csv:4: "):
            self.assertIn(wanted, "\n".join(err), said)
