import sqlite3

from swimschool.database import STEPS

from .case import ServerCase


class SchoolTest(ServerCase):
    def test_enrol_charges_lessons_to_come(self):
        family, child = self.family("Bo")
        course = self.course()
        self.at("2026-03-04 16:30")
        self.assertEqual(self.enrol(child, course, token=family["token"])["status"], "active")
        account = self.ok("GET", f"/families/{family['id']}/account", token=family["token"])
        self.assertEqual((account["owes_cents"], account["lines"][0]["kind"]), (4500, "charge"))
        self.assertEqual(self.ok("GET", f"/courses/{course}")["free"], 1)

    def test_leave_gives_money_back(self):
        family, child = self.family("Bo")
        enrolment = self.enrol(child, self.course(price_cents=1000, lessons=3))["id"]
        self.at("2026-03-11 17:00")
        self.assertEqual(self.ok("DELETE", f"/enrolments/{enrolment}")["status"], "left")
        lines = self.ok("GET", f"/families/{family['id']}/account")["lines"]
        self.assertEqual([line["cents"] for line in lines], [999, -333])
        self.refused("not_active", "DELETE", f"/enrolments/{enrolment}")

    def test_refusals(self):
        _, bo, cy, di = self.family("Bo", "Cy", "Di")
        course, clash = self.course(), self.course(time="17:00", first_day="2026-03-11")
        self.enrol(bo, course)
        for code, child, wanted in (("already_in", bo, course), ("clash", bo, clash),
                                    ("wrong_level", bo, self.course(level=3))):
            self.refused(code, "POST", "/enrolments", {"child": child, "course": wanted})
        self.enrol(cy, course)
        self.refused("full", "POST", "/enrolments", {"child": di, "course": course})
        self.at("2026-03-25 16:30")
        self.refused("course_over", "POST", "/enrolments", {"child": di, "course": course})

    def test_own_family_only(self):
        family, child = self.family("Bo")
        other, _ = self.family("Cy")
        enrolment = self.enrol(child, self.course())["id"]
        for method, path in (("GET", f"/families/{family['id']}/account"), ("DELETE", f"/enrolments/{enrolment}")):
            self.refused("not_found", method, path, token=other["token"])
        self.refused("office_only", "GET", "/log", token=other["token"])
        self.refused("unauthorized", "GET", "/courses", token="x")

    def test_register_and_log(self):
        family, bo, ada = self.family("Bo", "Ada")
        course = self.course()
        self.enrol(bo, course, token=family["token"])
        self.enrol(ada, course)
        self.assertEqual([row["name"] for row in self.ok("GET", f"/courses/{course}/register")["children"]], ["Ada", "Bo"])
        self.assertEqual([(line["who"], line["action"], line["subject"]) for line in self.ok("GET", "/log")["log"][-2:]],
                         [(f"family {family['id']}", "enrol", "enrolment 1"), ("office", "enrol", "enrolment 2")])

    def test_database_of_version_1(self):
        db = sqlite3.connect(self.db)
        db.executescript(STEPS[0])
        db.executescript("""
            PRAGMA user_version = 1;
            INSERT INTO families VALUES (1, 'Old', 'old');
            INSERT INTO children VALUES (1, 1, 'Bo', 2), (2, 1, 'Cy', 2);
            INSERT INTO courses VALUES (1, 'Frogs', 2, '2026-03-04', '16:30', 4, 1, 6000);
            INSERT INTO enrolments VALUES (1, 1, 1), (2, 2, 1);
        """)
        db.close()
        self.assertEqual(self.ok("GET", "/courses/1")["free"], 0)
        self.assertEqual([row["status"] for row in self.ok("GET", "/families/1/enrolments", token="old")["enrolments"]],
                         ["active", "active"])
