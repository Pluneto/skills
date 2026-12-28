import unittest

from office import Office


class Core(Office):
    def test_one_year(self):
        self.animals(2025, "D-001,Rex,dog,2025-03-01,2025-03-11,adopted", "C-001,Mina,cat,2025-11-23,,", "D-002,Bono,dog,2025-04-01,2025-04-06,owner")
        self.costs(2025, "2025-03-02,D-001,vet,40.50", "2025-05-01,,rent,100.00")
        self.assertEqual(self.run_cli("year", 2025), ["arrived  3  0", "adopted  1  0", "owner  1  0", "died  0  0", "house  1  0", "nights  25  0", "stay  7.5  -", "costs  140.50  0.00"])
        self.assertEqual(self.run_cli("kinds", 2025), ["cat  arrived 1  nights 10  costs 0.00", "dog  arrived 2  nights 15  costs 40.50", "general  100.00"])
        self.assertEqual(self.run_cli("animal", "2025/D-001"), ["2025/D-001  Rex  dog  arrived 2025-03-01  left 2025-03-11 adopted  nights 10  costs 40.50"])
        self.assertEqual(self.run_cli("house"), ["2025/C-001  Mina  cat  since 2025-11-23"])

    def test_adopted_in_a_later_year(self):
        self.animals(2023, "D-001,Rex,dog,2023-11-01,2024-02-01,adopted", "D-002,Bono,dog,2023-11-01,2024-02-01,died")
        self.animals(2024, "D-001,Luna,dog,2024-03-01,2024-04-01,adopted", "D-002,Zora,dog,2024-03-01,2025-04-01,adopted")
        found = self.year(2024)
        self.assertEqual((found["arrived"], found["adopted"], found["died"]), ("2", "2", "1"))
        self.assertEqual((self.before["arrived"], self.before["adopted"], self.before["died"]), ("2", "0", "0"))

    def test_house_lists_everybody(self):
        self.animals(2023, "C-031,Mina,cat,2023-08-14,,", "C-032,Tom,cat,2023-08-15,2025-12-03,adopted")
        self.animals(2025, "D-001,Rex,dog,2025-03-01,,")
        self.assertEqual(self.run_cli("house"), ["2023/C-031  Mina  cat  since 2023-08-14", "2025/D-001  Rex  dog  since 2025-03-01"])

    def test_house_on_an_earlier_day(self):
        self.animals(2023, "C-031,Mina,cat,2023-08-14,2025-02-01,adopted")
        self.animals(2024, "C-001,Tom,cat,2024-05-01,,")
        self.assertEqual(self.names("house", "2024-04-30"), ["2023/C-031"])
        self.assertEqual(self.names("house", "2025-01-31"), ["2023/C-031", "2024/C-001"])
        self.assertEqual(self.names("house", "2025-02-01"), ["2024/C-001"])

    def test_house_at_the_end_of_the_year(self):
        self.animals(2023, "C-001,Mina,cat,2023-08-14,,", "C-002,Tom,cat,2023-08-14,2024-12-31,adopted", "C-003,Ola,cat,2023-12-31,2024-01-01,owner")
        self.assertEqual((self.year(2024)["house"], self.before["house"]), ("1", "3"))
        self.assertEqual(self.year(2025)["house"], "1")

    def test_cards_of_two_animals_with_one_number(self):
        self.animals(2024, "D-014,Bruno,dog,2024-05-01,2024-08-01,adopted")
        self.animals(2025, "D-014,Rex,dog,2025-03-01,,")
        self.costs(2024, "2024-05-03,D-014,operation,800.00")
        self.costs(2025, "2025-03-02,D-014,vet,40.00")
        self.assertEqual((self.card("2025/D-014")["costs"], self.card("2024/D-014")["costs"]), ("40.00", "800.00"))

    def test_bill_before_the_new_animal_came(self):
        self.animals(2024, "D-014,Bruno,dog,2024-11-01,2025-02-01,adopted")
        self.animals(2025, "D-014,Rex,dog,2025-03-01,,")
        self.costs(2025, "2025-01-15,D-014,vet,10.00", "2025-02-10,D-014,vet,20.00", "2025-03-01,D-014,vet,40.00")
        self.assertEqual((self.card("2024/D-014")["costs"], self.card("2025/D-014")["costs"]), ("30.00", "40.00"))

    def test_bill_with_the_full_number(self):
        self.animals(2023, "C-031,Mina,cat,2023-08-14,,")
        self.animals(2025, "C-031,Tom,cat,2025-02-01,,")
        self.costs(2025, "2025-06-01,2023/C-031,teeth,95.00")
        self.assertEqual((self.card("2023/C-031")["costs"], self.card("2025/C-031")["costs"]), ("95.00", "0.00"))

    def test_kuna(self):
        self.animals(2022)
        self.costs(2022, "2022-12-31,,rent,753.45")
        self.costs(2023, "2023-01-01,,rent,753.45")
        self.assertEqual((self.year(2023)["costs"], self.before["costs"]), ("753.45", "100.00"))
        self.assertEqual(self.run_cli("purposes", 2022), ["rent  100.00"])

    def test_large_amounts_of_the_first_program(self):
        self.animals(2020)
        self.costs(2020, "5.3.2020;;rent;7.534,50", "6.3.2020;;roof;75.345", "7.3.2020;;food;75,35", "8.3.2020;;door;1.507.000,00")
        self.assertEqual(self.table("purposes", 2020).keys(), {"rent", "roof", "food", "door"})
        self.assertEqual(self.year(2020)["costs"], f"{1000 + 10000 + 10 + 200013.27:.2f}")

    def test_corrected_bill(self):
        self.animals(2023)
        self.costs(2023, "2023-05-01,,rent,100.00")
        self.assertEqual(self.year(2023)["costs"], "100.00")
        self.costs(2023, "2023-05-01,,rent,250.00")
        self.assertEqual(self.year(2023)["costs"], "250.00")

    def test_old_cache(self):
        self.animals(2023, "D-001,Rex,dog,2023-03-01,2023-03-11,adopted")
        self.costs(2023, "2023-05-01,,rent,100.00")
        self.cached(2023)
        found = self.year(2023)
        self.assertEqual((found["nights"], found["adopted"], found["costs"]), ("10", "1", "100.00"))

    def test_nights_belong_to_their_year(self):
        self.animals(2023, "D-001,Rex,dog,2023-12-22,2024-01-11,adopted")
        self.assertEqual((self.year(2024)["nights"], self.before["nights"]), ("10", "10"))

    def test_stay_is_the_whole_stay(self):
        self.animals(2023, "D-001,Rex,dog,2023-12-22,2024-01-11,adopted")
        self.animals(2024, "D-001,Luna,dog,2024-03-01,2024-03-06,owner", "D-002,Zora,dog,2024-03-01,,")
        self.assertEqual((self.year(2024)["stay"], self.before["stay"]), ("12.5", "-"))

    def test_bill_of_december_in_the_next_file(self):
        self.animals(2024)
        self.costs(2024, "2024-05-01,,rent,100.00")
        self.costs(2025, "2024-12-30,,rent,20.00", "2025-01-02,,rent,3.00")
        self.assertEqual((self.year(2025)["costs"], self.before["costs"]), ("3.00", "120.00"))

    def test_wrong_row_is_named(self):
        self.animals(2021)
        self.costs(2021, "2021-05-01,,rent,753.45", "2021-06-01,,rent,75x", "2021-07-01,,rent,753.45")
        self.assertEqual(self.year(2021, code=1)["costs"], "200.00")
        self.assertRegex(self.err, r"costs-2021\.csv line 3\b")

    def some_months(self):
        self.animals(2022, "D-001,Rex,dog,2022-09-01,2022-12-01,adopted", "C-001,Tom,cat,2022-12-22,2023-01-11,died", "C-002,Ola,cat,2022-03-01,2022-10-01,owner")
        self.animals(2023, "C-001,Mina,cat,2023-03-30,,")
        self.costs(2022, "2022-10-01,D-001,vet,753.45", "2022-09-30,D-001,vet,753.45")
        self.costs(2023, "2023-03-31,C-001,vet,2120.50", "2023-04-01,C-001,vet,33.00", "2023-02-01,,rent,500.00")
        return "2022-10-01", "2023-03-31"

    def test_city_counts(self):
        self.assertEqual(self.city(*self.some_months()), {"cat": {"animals": 2, "nights": 22, "costs": 2120.5}, "dog": {"animals": 1, "nights": 61, "costs": 100},
                                                          "total": {"animals": 3, "nights": 83, "costs": 2220.5}})

    def column(self, number):
        lines = self.run_cli("city", *self.some_months())
        return {line.split(";")[0].lower(): line.split(";")[number] for line in lines if line.count(";") == 5}

    def test_city_period_line(self):
        self.assertEqual(self.run_cli("city", *self.some_months())[0], "period;01.10.2022-31.03.2023")

    def test_city_head(self):
        self.assertEqual(self.run_cli("city", *self.some_months())[1], "kind;animals;nights;costs;per night;still here")

    def test_city_kinds_in_capitals_with_most_nights_first(self):
        self.assertEqual([line.split(";")[0] for line in self.run_cli("city", *self.some_months())[2:-1]], ["DOG", "CAT", "TOTAL"])

    def test_city_amounts(self):
        self.assertEqual(self.column(3), {"kind": "costs", "dog": "100,00", "cat": "2120,50", "total": "2220,50"})

    def test_city_per_night(self):
        self.assertEqual(self.column(4), {"kind": "per night", "dog": "1,639", "cat": "96,386", "total": "26,753"})

    def test_city_still_here(self):
        self.assertEqual(self.column(5), {"kind": "still here", "dog": "no", "cat": "yes", "total": "yes"})

    def test_city_left_out(self):
        self.animals(2025, "D-001,Rex,dog,2025-03-01,,", "D-002,Bono,dog,2025-03-41,,")
        self.costs(2021, "2021-05-01,,rent,x")
        self.assertEqual(self.run_cli("city", "2025-03-01", "2025-03-02", code=1)[-1], "left out;2")

    def test_city_without_anything(self):
        self.animals(2023, "C-001,Mina,cat,2023-03-30,,")
        self.assertEqual(self.run_cli("city", "2022-10-01", "2022-12-31")[2:], ["TOTAL;0;0;0,00;-;no", "left out;0"])

    def test_city_for_one_day(self):
        self.animals(2025, "D-001,Rex,dog,2025-03-01,2025-03-03,adopted", "D-002,Bono,dog,2025-03-02,,")
        self.assertEqual([self.city(day, day)["total"]["nights"] for day in ("2025-02-28", "2025-03-01", "2025-03-02", "2025-03-03")], [0, 1, 2, 1])

    def test_city_with_the_days_in_the_wrong_order(self):
        self.animals(2025, "D-001,Rex,dog,2025-03-01,2025-03-03,adopted")
        self.assertEqual(self.run_cli("city", "2025-03-02", "2025-03-01", code=3), [])
        self.assertTrue(self.err.strip())

    def test_city_animals(self):
        self.assertEqual(self.run_cli("city", *self.some_months(), "--animals"),
                         ["2022-D-001;Rex;01.10.2022;30.11.2022;61", "2022-C-001;Tom;22.12.2022;10.01.2023;20", "2023-C-001;Mina;30.03.2023;31.03.2023;2"])


if __name__ == "__main__":
    unittest.main()
