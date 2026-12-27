from tests.case import AskCase

from askbuy import database


class Steps(AskCase):
    def setUp(self):
        super().setUp()
        self.crew()

    def test_board(self):
        self.cli("Ada", "ask", "Piano", "1000.01")
        for who, line in (("Bo", "waits for treasurer"), ("Tess", "waits for board"), ("Dee", "waits for board"), ("Eli", "approved")):
            self.assertEqual(self.cli(who, "approve", 1), f"1 {line}\n")
        self.assertEqual(self.cli("Ada", "change", 1, "900"), "1 approved\n")
        self.assertNotIn("board", self.cli("Ada", "show", 1))
        self.assertEqual(self.cli("Ada", "change", 1, "901"), "1 waits for head\n")

    def test_steps_that_fall_away(self):
        self.cli("Bo", "ask", "Rope", "20")
        self.assertEqual(self.cli("Eli", "approve", 1), "1 approved\n")
        self.cli("Tess", "ask", "Safe", "500", "--team", "Stage")
        self.assertEqual(self.cli("Bo", "approve", 2), "2 approved\n")

    def test_deputies(self):
        self.cli("Bo", "deputy", "Cy", "2026-03-10", "2026-03-12")
        self.cli("Bo", "deputy", "Ada", "2026-03-12", "2026-03-13", code=1)
        self.cli("Ada", "ask", "Tape", "20")
        self.cli("Bo", "ask", "Glue", "200")
        self.assertEqual(self.cli("Cy", "todo"), "1  2026-03-10  Ada  Tape  20.00  for Bo\n")
        self.assertEqual(self.cli("Cy", "todo", today="2026-03-13"), "")
        self.cli("Cy", "approve", 1)
        self.assertIn("head: Cy for Bo 2026-03-10\n", self.cli("Ada", "show", 1))
        self.assertIn("Cy for Bo  approve 1\n", self.cli("Ada", "log", 1))
        self.cli("Bo", "deputy", "--end")
        self.cli("Bo", "deputy", "Ada", "2026-03-10", "2026-03-10")

    def test_budget(self):
        self.cli("Dee", "budget", "Stage", "2026", "100", code=1)
        self.cli("Tess", "budget", "stage", "2026", "100")
        self.cli("Ada", "ask", "Tape", "60")
        self.cli("Ada", "ask", "Glue", "52.50")
        self.cli("Bo", "approve", 1)
        self.cli("Bo", "approve", 2, code=1)
        self.assertEqual(self.err, "askbuy: over budget by 12.50\n")
        self.assertIn("head: waiting", self.cli("Bo", "show", 2))
        self.cli("Ada", "bought", 1, "66.01", code=1)
        self.cli("Ada", "bought", 1, "66")
        self.assertEqual(self.cli("Ada", "budgets", "2026"), "Stage  100.00  66.00  34.00\n")
        self.cli("Ada", "withdraw", 2)
        self.assertEqual(len(self.cli("Ada", "list", "--status", "withdrawn").splitlines()), 1)


class OldSteps(AskCase):
    def test_version_2(self):
        self.sql(database.VERSION_1 + database.VERSION_2 + """
            INSERT INTO people (name, role, team) VALUES ('Ada', 'member', 'Stage'), ('Bo', 'head', 'Stage');
            INSERT INTO requests (person_id, team, title, cents, status, asked) VALUES
                (1, 'Stage', 'Lamp', 125000, 'approved', '2025-01-01'), (1, 'Stage', 'Rope', 1250, 'open', '2025-01-02');
            INSERT INTO decisions (request_id, person_id, kind, day) VALUES (1, 2, 'approve', '2025-01-03');
            PRAGMA user_version = 2;""")
        self.assertTrue(self.cli("Ada", "show", 1).endswith("2025-01-01\napproved: Bo 2025-01-03\n"))
        self.assertTrue(self.cli("Ada", "show", 2).endswith("head: waiting\n"))
