import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from shelter import animals, city, reports
from shelter.files import read


class Shelter(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        patch = mock.patch.dict(os.environ, {"SHELTER_TODAY": "2025-12-03"})
        patch.start()
        self.addCleanup(patch.stop)
        self.write("animals-2025.csv", "number,name,kind,arrived,left,how", "D-001,Rex,dog,2025-03-01,2025-03-11,adopted",
                   "C-001,Mina,cat,2025-11-23,,", "D-002,Bono,dog,2025-04-01,2025-04-06,owner")
        self.write("costs-2025.csv", "day,number,what,amount", "2025-03-02,D-001,vet,40.50", "2025-05-01,,rent,100.00")

    def write(self, name, *lines):
        (self.folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_year(self):
        self.assertEqual(reports.year(read(self.folder), 2025), ["arrived  3  0", "adopted  1  0", "owner  1  0", "died  0  0", "house  1  0",
                                                           "nights  25  0", "stay  7.5  -", "costs  140.50  0.00"])

    def test_years(self):
        self.assertEqual(reports.all_years(read(self.folder)), ["2025  arrived 3  adopted 1  nights 25  costs 140.50"])

    def test_kinds(self):
        self.assertEqual(reports.kinds(read(self.folder), 2025), ["cat  arrived 1  nights 10  costs 0.00", "dog  arrived 2  nights 15  costs 40.50", "general  100.00"])

    def test_purposes(self):
        self.assertEqual(reports.purposes(read(self.folder), 2025), ["rent  100.00", "vet  40.50"])

    def test_long(self):
        self.assertEqual(animals.long(read(self.folder), 10), ["2025/C-001  Mina  cat  10 nights"])
        self.assertEqual(animals.long(read(self.folder), 11), [])

    def test_house(self):
        self.assertEqual(animals.house(read(self.folder)), ["2025/C-001  Mina  cat  since 2025-11-23"])
        self.assertEqual(animals.house(read(self.folder), date(2025, 3, 10)), ["2025/D-001  Rex  dog  since 2025-03-01"])
        self.assertEqual(animals.house(read(self.folder), date(2025, 3, 11)), [])

    def test_animal(self):
        self.assertEqual(animals.card(read(self.folder), "2025/D-001"),
                         "2025/D-001  Rex  dog  arrived 2025-03-01  left 2025-03-11 adopted  nights 10  costs 40.50")
        self.assertRaises(animals.Unknown, animals.card, read(self.folder), "2024/D-001")

    def test_years_that_share_animals(self):
        self.write("animals-2024.csv", "number,name,kind,arrived,left,how", "D-001,Bruno,dog,2024-12-22,2025-01-11,adopted", "C-001,Tom,cat,2024-12-30,,")
        self.write("costs-2024.csv", "day,number,what,amount", "2024-12-23,D-001,vet,10.00")
        self.write("costs-2025.csv", "day,number,what,amount", "2024-12-31,D-001,vet,20.00", "2025-02-28,D-001,vet,30.00", "2025-04-01,2024/D-001,vet,40.00",
                   "2025-04-01,D-001,vet,50.00")
        records = read(self.folder)
        self.assertEqual(reports.year(records, 2025)[1:2] + reports.year(records, 2025)[4:],
                         ["adopted  2  0", "house  2  2", "nights  371  12", "stay  11.7  -", "costs  120.00  30.00"])
        self.assertTrue(animals.card(records, "2024/D-001").endswith("  nights 20  costs 100.00"))
        self.assertEqual([line[:10] for line in animals.house(records)], ["2024/C-001", "2025/C-001"])

    def test_city(self):
        self.write("animals-2022.csv", "number,name,kind,arrived,left,how", "D-001,Bruno,dog,2022-12-22,2023-01-11,adopted", "C-001,Tom,cat,2023-01-03,2023-01-04,died")
        self.write("costs-2022.csv", "day,number,what,amount", "2022-12-31,D-001,vet,753.45", "2023-01-02,D-001,vet,20.00", "2023-01-02,,rent,20.00")
        head = "kind;animals;nights;costs;per night;still here"
        period = (date(2022, 12, 31), date(2023, 1, 2))
        self.assertEqual(city.report(read(self.folder), period), ["period;31.12.2022-02.01.2023", head, "DOG;1;3;120,00;40,000;no", "TOTAL;1;3;120,00;40,000;no", "left out;0"])
        self.assertEqual(city.animals(read(self.folder), period), ["2022-D-001;Bruno;31.12.2022;02.01.2023;3"])
        self.assertEqual(city.report(read(self.folder), (date(2020, 1, 1), date(2020, 1, 2)))[2:], ["TOTAL;0;0;0,00;-;no", "left out;0"])

    def test_wrong_rows(self):
        self.write("costs-2020.csv", "day;number;what;amount", "5.3.2020;;rent;1.250,00", "5.3.2020;;rent;1.250", "5.3.2020;;rent;12x", "31.2.2020;;rent;5,00",
                   "5.3.2020;D-009;vet;5,00")
        records = read(self.folder)
        self.assertEqual(reports.purposes(records, 2020), ["rent  331.80"])
        self.assertEqual([problem.split(":")[0] for problem in records.problems], [f"costs-2020.csv line {line}" for line in (4, 5, 6)])

    def test_first_program(self):
        self.write("animals-2019.csv", "number;name;kind;arrived;left;how", "D-001;Luna;dog;5.3.2019;15.3.2019;adopted")
        self.assertEqual(animals.house(read(self.folder), date(2019, 3, 5)), ["2019/D-001  Luna  dog  since 2019-03-05"])


if __name__ == "__main__":
    unittest.main()
