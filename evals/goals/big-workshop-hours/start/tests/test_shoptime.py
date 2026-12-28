import json

from tests.case import ShopCase


class Shoptime(ShopCase):
    def setUp(self):
        super().setUp()
        self.cli("person", "add", "Ada", "--rate", "45", "--badge", "0042")
        self.cli("person", "add", "bo", "--rate", "40.50")
        self.cli("job", "add", "B12", "Oven door", "--customer", "Café Blau", "--budget", "10:30")
        self.cli("job", "add", "INT1", "Tidying up", "--internal")

    def test_lists(self):
        self.cli("person", "rate", "ada", "48", "--from", "2026-04-01")
        self.assertEqual(self.cli("person", "list"), "Ada  0042  48.00\nbo  40.50\n")
        self.cli("job", "close", "b12", "--on", "2026-04-01")
        self.assertEqual(self.cli("job", "list"),
                         "B12 Oven door  Café Blau  10:30  closed 2026-04-01\nINT1 Tidying up  internal\n")

    def test_names_and_badges_are_unique(self):
        self.cli("person", "add", "ADA", "--rate", "1", code=1)
        self.cli("person", "badge", "bo", "0042", code=1)
        self.cli("person", "badge", "bo", "42")
        self.cli("job", "add", "b12", "Again", "--customer", "X", code=1)

    def test_log_fix_and_drop(self):
        self.assertEqual(self.cli("log", "ada", "b12", "2026-03-02", "1:31", "--note", "hinges"), "entry 1\n")
        self.assertEqual(self.cli("hours"), "1  2026-03-02  Ada  B12  1:35  hinges\ntotal  1:35\n")
        self.cli("fix", 1, "--time", "0:30", "--who", "bo")
        self.assertEqual(self.cli("hours", "--who", "BO", "--month", "2026-03"), "1  2026-03-02  bo  B12  0:30  hinges\ntotal  0:30\n")
        self.cli("drop", 1)
        self.assertEqual(self.cli("log", "bo", "INT1", "2026-03-02", "1:00"), "entry 2\n")

    def test_rules_for_entries(self):
        self.cli("job", "close", "B12", "--on", "2026-03-31")
        for args in (("ada", "B12", "2026-04-01", "1:00"), ("ada", "INT1", "2026-04-11", "1:00"), ("ada", "INT1", "2026-04-01", "16:01"),
                     ("ada", "INT1", "2026-04-01", "0:00"), ("cy", "INT1", "2026-04-01", "1:00"), ("ada", "X", "2026-04-01", "1:00")):
            self.cli("log", *args, code=1)
        self.cli("log", "ada", "B12", "2026-03-31", "16:00")

    def test_rename_changes_the_hours(self):
        self.cli("log", "ada", "B12", "2026-03-02", "1:00")
        self.cli("person", "rename", "ada", "Ada E")
        self.assertIn("Ada E", self.cli("hours"))

    def test_journal(self):
        self.cli("log", "ada", "B12", "2026-03-02", "1:00", "--note", "two words")
        self.cli("log", "ada", "B99", "2026-03-02", "1:00", code=1)
        self.cli("fix", 1, "--time", "1:00")
        self.cli("hours")
        lines = (self.folder / "journal.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[-1], "2026-04-10  log ada B12 2026-03-02 1:00 --note 'two words'")

    def test_old_folder(self):
        self.write("people.json", [{"name": "Cy", "rate": 39.9, "phone": "123"}])
        self.write("jobs.json", {"A1": {"title": "Gate", "customer": "Dee", "budget_hours": 1.5},
                                 "A2": {"title": "Sweeping", "customer": "-", "budget_hours": None}})
        self.write("hours.jsonl", [{"who": "Cy", "job": "A1", "date": "02.03.2024", "hours": 1.75},
                                   {"who": "Cy", "job": "A2", "date": "01.03.2024", "hours": 0.5}])
        (self.folder / "next.txt").unlink(missing_ok=True)
        self.assertEqual(self.cli("person", "list"), "Cy  39.90\n")
        self.assertEqual(self.cli("job", "list"), "A1 Gate  Dee  1:30\nA2 Sweeping  internal\n")
        self.assertEqual(self.cli("hours"), "2  2024-03-01  Cy  A2  0:30\n1  2024-03-02  Cy  A1  1:45\ntotal  2:15\n")
        self.assertEqual(self.cli("log", "cy", "a1", "2026-03-02", "1:00"), "entry 3\n")
        first = json.loads((self.folder / "hours.jsonl").read_text().splitlines()[0])
        self.assertEqual(first, {"who": "Cy", "job": "A1", "day": "2024-03-02", "minutes": 105, "id": 1, "note": ""})
