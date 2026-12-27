from tests.case import ShopCase


class Month(ShopCase):
    def setUp(self):
        super().setUp()
        self.cli("person", "add", "Ada", "--rate", "45", "--badge", "0042")
        self.cli("person", "add", "bo", "--rate", "40.50", "--badge", "7")
        self.cli("job", "add", "B12", "Oven door", "--customer", "Café Blau", "--budget", "8:00")
        self.cli("job", "add", "INT1", "Tidying up", "--internal")

    def clock(self, *rows, code=0, flags=()):
        file = self.folder.parent / "clock.csv"
        file.write_text("\n".join(["badge;job;in;out;break", *rows]) + "\n", encoding="utf-8")
        return self.cli("import", file, *flags, code=code)

    def test_import_and_report(self):
        rows = ["0042;b12;02.03.2026 08:00;02.03.2026 12:31;30", "7;B12;02.03.2026 22:00;03.03.2026 02:00;15",
                "7;INT1;04.03.2026 08:00;04.03.2026 09:00;", "8;B12;04.03.2026 08:00;04.03.2026 09:00;"]
        self.assertEqual(self.clock(*rows, code=3, flags=["--dry-run"]), "imported 3, known 0, rejected 1\n")
        self.assertEqual(self.cli("hours"), "total  0:00\n")
        self.clock(*rows, code=3)
        self.assertEqual((self.folder.parent / "clock.csv.rejected").read_text().splitlines()[1], rows[3] + ";unknown badge")
        self.assertEqual(self.cli("report", "2026-03", "--csv", self.folder.parent / "out.csv"), "2026-03\n"
                         "Café Blau  7:50  335.63\n  B12 Oven door  7:50  335.63\n    Ada  4:05  183.75\n    bo  3:45  151.88\n"
                         "internal  1:00  -\n  INT1 Tidying up  1:00  -\n    bo  1:00  -\ntotal  8:50  335.63\n")
        self.assertEqual((self.folder.parent / "out.csv").read_text(encoding="utf-8").splitlines()[1:],
                         ["2026-03;Café Blau;B12;Ada;4,08;183,75", "2026-03;Café Blau;B12;bo;3,75;151,88", "2026-03;;INT1;bo;1,00;"])
        self.cli("drop", 1)
        self.assertEqual(self.clock(*rows[:3]), "imported 0, known 3, rejected 0\n")
        self.assertFalse((self.folder.parent / "clock.csv.rejected").exists())

    def test_locked_month(self):
        self.cli("log", "ada", "B12", "2026-03-31", "8:05")
        self.cli("log", "ada", "B12", "2026-04-01", "1:00")
        shown = self.cli("report", "2026-03")
        self.assertIn("  over budget\n", shown)
        self.cli("lock", "2026-04", code=1)
        self.cli("lock", "2026-03")
        for args in (("log", "ada", "B12", "2026-03-01", "1:00"), ("fix", 2, "--day", "2026-03-01"), ("fix", 1, "--day", "2026-04-01"),
                     ("drop", 1), ("lock", "2026-03")):
            self.cli(*args, code=1)
            self.assertIn("2026-03 is locked", self.err)
        self.clock("0042;B12;31.03.2026 23:00;01.04.2026 01:00;", code=3)
        self.cli("person", "rename", "ada", "Zoe")
        self.assertEqual(self.cli("report", "2026-03"), shown)
        self.assertEqual(self.cli("months"), "2026-03  locked\n2026-04  open\n")
        self.cli("unlock", "2026-03")
        self.assertIn("Zoe", self.cli("report", "2026-03"))
