import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from shelter import animals, reports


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
        self.assertEqual(reports.year(self.folder, 2025), ["arrived  3  0", "adopted  1  0", "owner  1  0", "died  0  0", "house  1  0",
                                                           "nights  25  0", "stay  7.5  -", "costs  140.50  0.00"])

    def test_years(self):
        self.assertEqual(reports.all_years(self.folder), ["2025  arrived 3  adopted 1  nights 25  costs 140.50"])

    def test_kinds(self):
        self.assertEqual(reports.kinds(self.folder, 2025), ["cat  arrived 1  nights 10  costs 0.00", "dog  arrived 2  nights 15  costs 40.50", "general  100.00"])

    def test_purposes(self):
        self.assertEqual(reports.purposes(self.folder, 2025), ["rent  100.00", "vet  40.50"])

    def test_long(self):
        self.assertEqual(animals.long(self.folder, 10), ["2025/C-001  Mina  cat  10 nights"])
        self.assertEqual(animals.long(self.folder, 11), [])

    def test_house(self):
        self.assertEqual(animals.house(self.folder), ["2025/C-001  Mina  cat  since 2025-11-23"])
        self.assertEqual(animals.house(self.folder, date(2025, 3, 10)), ["2025/D-001  Rex  dog  since 2025-03-01"])
        self.assertEqual(animals.house(self.folder, date(2025, 3, 11)), [])

    def test_animal(self):
        self.assertEqual(animals.card(self.folder, "2025/D-001"),
                         "2025/D-001  Rex  dog  arrived 2025-03-01  left 2025-03-11 adopted  nights 10  costs 40.50")
        self.assertRaises(animals.Unknown, animals.card, self.folder, "2024/D-001")

    def test_first_program(self):
        self.write("animals-2019.csv", "number;name;kind;arrived;left;how", "D-001;Luna;dog;5.3.2019;15.3.2019;adopted")
        self.assertEqual(animals.house(self.folder, date(2019, 3, 5)), ["2019/D-001  Luna  dog  since 2019-03-05"])


if __name__ == "__main__":
    unittest.main()
