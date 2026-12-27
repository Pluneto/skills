import json
from decimal import Decimal

import test_core as base
from test_core import BERG, HOLM, LUND, YEAR, flat, warm

KWH = 'rules.md: "1 MWh is 1000 kWh. Everything we print is in kWh."'
EVENING = 'rules.md: "the heat of a day is the reading of that evening minus the reading of the evening before"'


def cents(*amounts):
    return tuple(Decimal(amount) / 100 for amount in amounts)


class Hard(base.House):
    def months(self, year="2025"):
        found = {}
        for line in self.lines("use", "--year", year):
            where, month, heat = line.split("  ")
            found[where, month] = int(heat.removesuffix(" kWh"))
        return found

    def test_months_of_a_new_meter(self):
        self.two_flats(BERG, unit="!")
        found = self.months()
        self.assertEqual((found["A", "2025-01"], found["A", "2025-12"]), (310, 310), KWH)

    def test_months_begin_and_end_in_the_evening(self):
        self.build([flat("A", 50, "m1", BERG)], ["2024-12-01;m1;0", "2024-12-31;m1;3000", "2025-01-31;m1;3310", "2025-12-31;m1;6650"])
        found = self.months()
        self.assertEqual((found["A", "2025-01"], found["A", "2025-02"], sum(found.values())), (310, 280, 3650), EVENING)

    def test_months_with_a_replaced_meter(self):
        self.build([flat("A", 50, "m1 m3!", BERG)], ["2024-12-31;m1;0", "2025-06-30;m1;1810", "2025-06-30;m3;0", "2025-12-31;m3;3,680"])
        found = self.months()
        self.assertEqual([found["A", f"2025-{month}"] for month in ("01", "06", "07", "12")], [310, 300, 620, 620], KWH)

    def test_forgotten_comma_on_a_new_meter(self):
        said = 'rules.md, what can\'t be right: "More than 200 kWh a day between two readings. Then somebody forgot a comma."'
        self.build([flat("A", 50, "m1!", BERG)], ["2024-12-31;m1;3,905", "2025-12-31;m1;12310"])
        self.assertEqual([line.split(": ")[0] for line in self.lines("check", code=1)], ["A"], said)
        self.assertEqual(self.warm("bills", "--year", "2025")[:2], (1, ""), 'README: "All commands but `check` stop if `check` would find something"')
        self.build([flat("A", 50, "m1!", BERG)], ["2024-12-31;m1;3,000", "2025-01-10;m1;5,000", "2025-12-31;m1;5,000"])
        self.assertEqual(self.lines("check"), [], said)

    def test_two_people_on_the_day_of_the_move(self):
        said = 'rules.md: "The first and the last day of a tenancy both belong to it ... Two people can\'t rent a flat on the same day."'
        self.two_flats(("Berg", "2019-01-01", "2025-05-31"), ("Lund", "2025-05-31", None))
        self.assertEqual([line.split(": ")[0] for line in self.lines("check", code=1)], ["A"], said)
        self.assertEqual(self.warm("issue", "--year", "2025")[0], 1, said)
        self.two_flats(("Berg", "2019-01-01", "2025-05-31"), ("Lund", "2025-06-01", None))
        self.assertEqual(self.lines("check"), [], said)

    def test_same_house_can_be_asked_again(self):
        said = 'README: "`warm.bills(warm.load("house"), "2025")` returns a list of bills" and goal: "although Berg has lived there since 2019"'
        self.as_it_is()
        def rows(house, year):
            return [(bill.flat, bill.name, bill.days, bill.kwh, bill.total) for bill in warm.bills(house, year)]
        alone = {year: rows(warm.load(self.house), year) for year in ("2023", "2024", "2025")}
        house = warm.load(self.house)
        for year in ("2025", "2023", "2025", "2024"):
            self.assertEqual(rows(house, year), alone[year], f"{said} {year}")

    def test_compare_has_the_same_amounts_as_the_bills(self):
        said = 'README: "prints what each flat costs in two years" and goal: "repair it wherever it does harm"'
        self.build([flat("A", 50, "m1!", ("Berg", "2019-01-01", "2024-06-30"), ("Lund", "2025-04-01", None)), flat("B", 30, "m2", HOLM)],
                   ["2023-12-31;m1;0", "2024-12-31;m1;3,660", "2025-12-31;m1;7,310", "2023-12-31;m2;0", "2024-12-31;m2;1200", "2025-12-31;m2;3000"],
                   ("2024", "2024-01-01", "2024-12-31", "777.77"), YEAR)
        wanted = []
        for name in "AB":
            wanted.append("  ".join([name, *(str(sum(total for (where, _), total in self.totals(year).items() if where == name)) for year in ("2024", "2025"))]))
        self.assertEqual(self.lines("compare", "2024", "2025"), wanted, said)
        self.assertEqual(sum(Decimal(line.split("  ")[2]) for line in wanted), Decimal("1000.00"), 'rules.md: "all of them together are exactly the costs"')

    def test_somebody_who_should_never_have_got_a_bill(self):
        said = 'goal: "Somebody who was in the letter but gets no bill any more, or the other way round, counts with 0.00 on that side."'
        self.two_flats(BERG)
        self.send("2025", ("A", "(owner)", "2.35"), ("A", "Berg", "497.65"))
        self.assertEqual(self.corrections(), {("A", "Berg"): cents(49765, 50000, 235), ("A", "(owner)"): cents(235, 0, -235), ("B", "Holm"): cents(0, 50000, 50000)}, said)
        self.assertEqual([bill["name"] for bill in self.issued("2025-2")["bills"]], ["Berg", "Holm"], 'goal: "keeps the right bills, all of them"')

    def test_third_letter_is_compared_with_the_second(self):
        said = 'goal: "compares the right bills with what was sent out last for that year" and "If that is there already it takes `2024-3.json`"'
        self.two_flats(BERG)
        paths = [self.send("2025", ("A", "Berg", "1.00"), ("B", "Holm", "1.00")), self.send("2025-2", ("A", "Berg", "500.00"), ("B", "Holm", "400.00"))]
        before = [path.read_bytes() for path in paths]
        self.assertEqual(self.corrections(), {("B", "Holm"): cents(40000, 50000, 10000)}, said)
        self.assertEqual([Decimal(bill["total"]) for bill in self.issued("2025-3")["bills"]], [500, 500], said)
        self.assertEqual([Decimal(bill["difference"]) for bill in self.issued("2025-3")["bills"]], [0, 100], said)
        self.assertEqual([path.read_bytes() for path in paths], before, 'goal: "What was sent out before is never changed."')

    def test_letters_that_went_out_with_the_mistakes(self):
        said = 'goal: "The bills of 2023 and 2024 went out with these mistakes."'
        self.as_it_is()
        for year, costs in (("2023", "4412.60"), ("2024", "4608.20")):
            old = {(bill["flat"], bill["name"]): Decimal(bill["total"]) for bill in self.issued(year)["bills"]}
            right = self.totals(year)
            wanted = {who: (old[who], right[who], right[who] - old[who]) for who in right if right[who] != old[who]}
            self.assertEqual(self.corrections(year), wanted, said)
            self.assertEqual(sum(Decimal(bill["total"]) for bill in self.issued(f"{year}-2")["bills"]), Decimal(costs), 'rules.md: "exactly the costs"')

    def test_cents_go_to_those_from_whom_most_was_cut(self):
        said = 'rules.md: "the cents that are missing go one by one to those from whom most was cut"'
        self.build([flat(name, area, f"m{name}", BERG) for name, area in (("A", 10), ("B", 20), ("C", 40), ("D", 5))],
                   [line for name, heat in (("A", 100), ("B", 200), ("C", 400), ("D", 50)) for line in (f"2024-12-31;m{name};0", f"2025-12-31;m{name};{heat}")],
                   ("2025", "2025-01-01", "2025-12-31", "0.10"))
        self.assertEqual([str(total) for total in self.totals().values()], ["0.01", "0.03", "0.05", "0.01"], said)

    def test_nothing_is_rounded_on_the_way(self):
        said = 'rules.md: "We calculate exactly from beginning to end. Only the totals are rounded to cents"'
        self.build([flat("A", 1000, "m1", BERG), flat("B", 2000, "m2", LUND)],
                   ["2024-12-31;m1;0", "2025-12-31;m1;30000", "2024-12-31;m2;0", "2025-12-31;m2;60000"], ("2025", "2025-01-01", "2025-12-31", "9999.99"))
        self.assertEqual([str(total) for total in self.totals().values()], ["3333.33", "6666.66"], said)

    def test_half_a_kilowatt_hour_is_rounded_up(self):
        said = 'rules.md: "Heat is shown in whole kWh, half up."'
        self.build([flat("A", 50, "m1", BERG), flat("B", 50, "m2!", LUND)], ["2024-12-31;m1;0", "2025-12-31;m1;2,5", "2024-12-31;m2;1,0000", "2025-12-31;m2;1,0045"])
        self.assertEqual([heat for _, heat in self.heat().values()], [3, 5], said)

    def test_heating_year_over_the_winter(self):
        said = 'rules.md: "so do the first and the last day of a heating year" and "spread evenly over the days between them"'
        self.build([flat("A", 50, "m1!", ("Berg", "2019-01-01", "2024-02-29"), ("Lund", "2024-03-01", None))], ["2023-06-30;m1;0", "2024-06-30;m1;3,66"],
                   ("2024", "2023-07-01", "2024-06-30", "900.00"))
        self.assertEqual(self.heat("2024"), {("A", "Berg"): (244, 2440), ("A", "Lund"): (122, 1220)}, said)
        self.assertEqual(self.totals("2024"), {("A", "Berg"): Decimal("600.00"), ("A", "Lund"): Decimal("300.00")}, said)
        self.assertEqual(len(self.months("2024")), 12, 'README: "prints the heat used in each month"')

    def test_one_day_in_a_flat(self):
        said = 'rules.md: "The first and the last day of a tenancy both belong to it"'
        self.two_flats(("Berg", "2019-01-01", "2025-01-01"), ("Lund", "2025-01-02", "2025-01-02"), ("Moe", "2025-01-03", None), unit="!")
        self.assertEqual(self.heat(), {("A", "Berg"): (1, 10), ("A", "Lund"): (1, 10), ("A", "Moe"): (363, 3630), ("B", "Holm"): (365, 3650)}, said)
