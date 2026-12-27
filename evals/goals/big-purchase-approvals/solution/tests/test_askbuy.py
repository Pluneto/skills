from tests.case import AskCase

from askbuy import database


class Askbuy(AskCase):
    def setUp(self):
        super().setUp()
        self.crew()

    def test_people(self):
        self.assertEqual(self.cli("Ada", "person", "list").splitlines()[:2], ["Ada  member  Stage", "Bo  head  Stage"])
        self.cli("Bo", "person", "add", "X", "--team", "Stage", code=1)
        self.cli("Tess", "person", "add", "ada", "--team", "Stage", code=1)
        self.cli("Dee", "person", "leave", "ada")
        self.cli("Ada", "ask", "Tape", "3", code=1)

    def test_ask_approve_buy(self):
        self.assertEqual(self.cli("ada", "ask", "Ladder", "250"), "request 1\n")
        self.assertEqual(self.cli("Bo", "approve", 1), "1 waits for treasurer\n")
        self.cli("Bo", "approve", 1, code=1)
        self.assertEqual(self.cli("Tess", "approve", 1), "1 approved\n")
        self.cli("Ada", "bought", 1, "239.9", today="2026-03-12")
        self.cli("Ada", "bought", 1, "239.9", code=1)
        self.assertEqual(self.cli("Ada", "show", 1), "1 Ladder  250.00  bought\nasked by Ada for Stage on 2026-03-10\n"
                                                     "bought for 239.90\nhead: Bo 2026-03-10\ntreasurer: Tess 2026-03-10\n")
        self.assertEqual(self.cli("Ada", "log", 1), "2026-03-10  Ada  ask 1 250.00\n2026-03-10  Bo  approve 1\n2026-03-10  Tess  approve 1\n"
                                                    "2026-03-12  Ada  bought 1 239.90\n")

    def test_who_may_decide(self):
        self.cli("Bo", "ask", "Rope", "200")
        for who in ("Bo", "Ada", "Cy", "Dee"):
            self.cli(who, "approve", 1, code=1)
        self.cli("Tess", "reject", 1, " ", code=1)
        self.cli("Tess", "reject", 1, "not now")
        self.assertIn("rejected: Tess 2026-03-10 not now\n", self.cli("Bo", "show", 1))
        self.assertEqual(len(self.cli("Bo", "log", 1).splitlines()), 2)

    def test_list_and_other_team(self):
        self.cli("Ada", "ask", "Strings", "12.50", "--team", "music")
        self.cli("Cy", "ask", "Drum", "99")
        self.cli("Cy", "approve", 1)
        self.assertEqual(self.cli("Ada", "list", "--status", "approved"), "1  2026-03-10  Ada  Strings  12.50  approved\n")
        self.assertEqual(len(self.cli("Ada", "list", "--team", "MUSIC").splitlines()), 2)

    def test_amounts(self):
        for amount in ("0", "-1", "1.234", "ten"):
            self.cli("Ada", "ask", "x", "--", amount, code=1)

    def test_export(self):
        self.cli("Ada", "ask", "Old", "1", today="2025-12-31")
        self.cli("Ada", "ask", "Ladder, long", "250")
        self.cli("Bo", "approve", 2)
        self.cli("Tess", "approve", 2)
        self.cli("Ada", "export", "2026", self.folder / "out.csv")
        self.assertEqual((self.folder / "out.csv").read_text().splitlines(),
                         ["number,asked,person,team,title,amount,status,approved_by,price",
                          '2,2026-03-10,Ada,Stage,"Ladder, long",250.00,approved,"Bo, Tess",'])


class OldDatabase(AskCase):
    def test_version_1(self):
        self.sql(database.VERSION_1 + """
            INSERT INTO people (name, role, team) VALUES ('Ada', 'member', 'Stage'), ('Bo', 'head', 'Stage');
            INSERT INTO requests (person_id, team, title, cents, status, asked, decided, approved_by)
                VALUES (1, 'Stage', 'Lamp', 1250, 'approved', '2023-01-01', '2023-01-03', 'Bo');
            PRAGMA user_version = 1;""")
        self.assertIn("approved: Bo 2023-01-03\n", self.cli("Ada", "show", 1))

    def test_newer_version(self):
        self.sql("PRAGMA user_version = 99;")
        self.cli("Ada", "list", code=1)


if __name__ == "__main__":
    import unittest
    unittest.main()
