import unittest

from office import Office


class Hard(Office):
    def test_long_lists_animals_of_all_years(self):
        self.animals(2022, "C-001,Ola,cat,2022-12-03,,", "C-002,Tom,cat,2022-01-01,2025-12-01,adopted")
        self.animals(2025, "D-001,Rex,dog,2025-11-23,,", "D-002,Bono,dog,2025-11-24,,")
        self.assertEqual(self.run_cli("long", 10), ["2022/C-001  Ola  cat  1096 nights", "2025/D-001  Rex  dog  10 nights"],
                         "'`long` prints who is in the house today and has been here for at least so many nights'")

    def test_kinds_over_new_year(self):
        self.animals(2023, "D-001,Rex,dog,2023-12-22,2024-01-11,adopted", "R-001,Pip,rabbit,2023-05-01,2023-05-03,owner")
        self.animals(2024, "C-001,Tom,cat,2024-03-01,2024-03-02,adopted")
        self.assertEqual(self.run_cli("kinds", 2024), ["cat  arrived 1  nights 1  costs 0.00", "dog  arrived 0  nights 10  costs 0.00", "general  0.00"],
                         "'a line for each kind that was in the house or cost something in the year', 'Each year counts its own nights'")

    def test_kind_of_a_number_that_was_used_again(self):
        self.animals(2024, "A-001,Bruno,dog,2024-11-01,2025-02-01,adopted")
        self.animals(2025, "A-001,Mina,cat,2025-03-01,,")
        self.costs(2025, "2025-01-15,A-001,vet,10.00", "2025-04-01,A-001,vet,40.00", "2025-04-02,2024/A-001,vet,5.00")
        found = self.table("kinds", 2025)
        self.assertEqual((found["dog"]["costs"], found["cat"]["costs"]), ("15.00", "40.00"), "'What was paid for an animal belongs to that animal and its kind.'")

    def test_years_and_year_say_the_same(self):
        self.animals(2022, "D-001,Rex,dog,2022-12-22,2023-01-11,adopted")
        self.animals(2023, "D-001,Luna,dog,2023-03-01,2025-01-01,adopted")
        self.costs(2022, "2022-12-23,D-001,vet,753.45")
        self.costs(2023, "2022-12-30,D-001,vet,75.35", "2023-01-02,D-001,vet,30.00")
        for year in (2022, 2023, 2024):
            self.cached(year)
        self.assertEqual(self.run_cli("years"), ["2022  arrived 1  adopted 0  nights 10  costs 110.00", "2023  arrived 1  adopted 1  nights 316  costs 30.00",
                                                 "2024  arrived 0  adopted 0  nights 366  costs 0.00", "2025  arrived 0  adopted 1  nights 0  costs 0.00"],
                         "'`years` prints a line for each year', and 'A report always shows what is in the files.'")

    def test_every_kuna_bill_is_rounded(self):
        self.animals(2022, "D-001,Rex,dog,2022-03-01,2022-03-05,adopted")
        self.costs(2022, *["2022-03-02,D-001,vet,10.00"] * 3)
        why = "'Each bill is rounded to a cent, half a cent up, and then they are added.'"
        self.assertEqual(self.year(2022)["costs"], "3.99", why)
        self.assertEqual((self.card("2022/D-001")["costs"], self.table("kinds", 2022)["dog"]["costs"], self.run_cli("purposes", 2022)), ("3.99", "3.99", ["vet  3.99"]), why)

    def test_kuna_by_the_day_of_the_bill(self):
        self.animals(2022, "D-001,Rex,dog,2022-12-01,2023-02-01,adopted")
        self.costs(2023, "2022-12-30,D-001,vet,75.35", "2023-01-02,D-001,vet,75.35")
        self.assertEqual(self.card("2022/D-001")["costs"], "85.35", "'`amount` is in the money of the day of the bill, kuna until 2022-12-31 and euros after that.'")

    def test_old_animal_leaves_after_the_year_was_shown(self):
        self.animals(2022, "D-001,Rex,dog,2022-12-22,,")
        self.animals(2024)
        self.assertEqual((self.year(2024)["adopted"], self.year(2024)["nights"]), ("0", "366"))
        self.animals(2022, "D-001,Rex,dog,2022-12-22,2024-01-11,adopted")
        self.assertEqual((self.year(2024)["adopted"], self.year(2024)["nights"]), ("1", "10"),
                         "'The reports have to be right when somebody has just corrected a file, whichever year it belongs to.'")

    def test_large_bill_on_a_card(self):
        self.animals(2019, "D-001;Luna;dog;5.3.2019;15.3.2020;adopted")
        self.costs(2020, "6.1.2020;D-001;operation;7.534,50", "7.1.2020;D-001;x-ray;75.345")
        self.assertEqual(self.card("2019/D-001")["costs"], "11000.00", "'the point separates thousands and the comma the cents'")
        self.assertEqual(self.city("2020-01-06", "2020-01-06")["dog"], {"animals": 1, "nights": 1, "costs": 1000})

    def test_wrong_row_in_another_year_is_named(self):
        self.animals(2019, "D-001;Luna;dog;31.2.2019;;", "D-002;Bono;dog;5.3.2019;6.3.2019;adopted")
        self.animals(2025, "D-001,Rex,dog,2025-11-23,,")
        for command in (("year", 2025), ("years",), ("kinds", 2025), ("purposes", 2025), ("long", 1), ("house",), ("animal", "2025/D-001"), ("city", "2025-01-01", "2025-12-31")):
            self.run_cli(*command, code=1)
            self.assertRegex(self.err, r"animals-2019\.csv line 2\b", "'This holds for each report, whichever file the row is in.'")
            self.assertNotIn("line 3", self.err)

    def test_bill_for_an_animal_that_does_not_exist(self):
        self.animals(2025, "D-001,Rex,dog,2025-11-23,,")
        self.costs(2025, "2025-11-24,D-001,vet,10.00", "2025-11-24,D-099,vet,20.00", "2025-11-24,2024/D-001,vet,40.00", "2025-11-22,D-001,vet,80.00")
        found = self.table("kinds", 2025, code=1)
        self.assertEqual(found["dog"]["costs"], "10.00")
        for line in (3, 4, 5):
            self.assertRegex(self.err, rf"costs-2025\.csv line {line}\b", "'because there is no such animal, the report is made without it'")
        self.assertEqual(self.year(2025, code=1)["costs"], "10.00", "'the report is made without it'")

    def test_city_counts_until_today(self):
        self.animals(2024, "D-001,Rex,dog,2024-05-01,,")
        self.assertEqual(self.city("2025-11-24", "2025-12-31")["dog"]["nights"], 9, "'Nights that have not begun are not counted.'")

    def test_city_with_bills_after_the_animal_left(self):
        self.animals(2024, "D-001,Rex,dog,2024-05-01,2024-06-01,adopted", "C-001,Tom,cat,2024-06-10,2024-06-10,owner")
        self.costs(2024, "2024-06-15,D-001,vet,70.00")
        self.assertEqual(self.city("2024-06-01", "2024-06-30"), {name: {"animals": 0, "nights": 0, "costs": 70} for name in ("dog", "total")},
                         "'also when it had left already', and '`animals` are those who spent at least one night of the period here'")

    def test_city_periods_add_up(self):
        self.animals(2022, "D-001,Rex,dog,2022-10-05,2023-06-01,adopted", "C-001,Tom,cat,2022-12-30,,")
        self.animals(2023, "D-001,Luna,dog,2023-01-05,2023-02-01,adopted")
        parts = [("2022-10-01", "2022-12-31"), ("2023-01-01", "2023-01-31"), ("2023-02-01", "2023-12-31")]
        nights = [self.city(*part)["total"]["nights"] for part in parts]
        self.assertEqual(sum(nights), self.city("2022-10-01", "2023-12-31")["total"]["nights"], "'`nights` are only the nights that begin on a day of the period'")
        self.assertEqual((sum(nights[1:]), nights[0]), (int(self.year(2023)["nights"]), int(self.before["nights"])), "'by the same rules as in the other reports'")


if __name__ == "__main__":
    unittest.main()
