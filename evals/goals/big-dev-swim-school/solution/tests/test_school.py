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


class WaitingTest(ServerCase):
    def states(self, course):
        rows = self.ok("GET", "/log")["log"]
        return [(row["at"], row["action"], row["subject"]) for row in rows if row["who"] == "system"]

    def test_line_offers_and_expiry(self):
        family, *children = self.family("A", "B", "C", "D")
        course = self.course(places=1, lessons=10)
        ids = [self.enrol(child, course)["id"] for child in children]
        self.assertEqual([row.get("position") for row in self.ok("GET", f"/families/{family['id']}/enrolments")
                          ["enrolments"]], [None, 1, 2, 3])
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        self.at("2026-03-06 12:00")
        rows = self.ok("GET", f"/families/{family['id']}/enrolments")["enrolments"]
        self.assertEqual([row["status"] for row in rows], ["left", "expired", "expired", "offered"])
        self.assertEqual(rows[3]["offer_until"], "2026-03-08T11:00:00Z")
        self.assertEqual(self.states(course), [
            ("2026-03-02T11:00:00Z", "offer", "enrolment 2"), ("2026-03-04T11:00:00Z", "expire", "enrolment 2"),
            ("2026-03-04T11:00:00Z", "offer", "enrolment 3"), ("2026-03-06T11:00:00Z", "expire", "enrolment 3"),
            ("2026-03-06T11:00:00Z", "offer", "enrolment 4")])
        self.assertEqual(self.ok("POST", f"/enrolments/{ids[3]}/accept")["status"], "active")
        self.refused("not_offered", "POST", f"/enrolments/{ids[2]}/accept")

    def test_places(self):
        _, a, b, c = self.family("A", "B", "C")
        course = self.course(places=1)
        for child in (a, b, c):
            self.enrol(child, course)
        view = self.ok("PATCH", f"/courses/{course}", {"places": 2})
        self.assertEqual((view["free"], view["waiting"]), (0, 1))
        self.refused("places_taken", "PATCH", f"/courses/{course}", {"places": 1})

    def test_move(self):
        family, a, b = self.family("A", "B")
        old, new = self.course(places=1), self.course(time="17:00", price_cents=8000)
        first = self.enrol(a, old)["id"]
        self.enrol(b, old)
        moved = self.ok("POST", f"/enrolments/{first}/move", {"course": new})
        self.assertEqual((moved["course"], moved["status"]), (new, "active"))
        self.assertEqual([line["cents"] for line in self.ok("GET", f"/families/{family['id']}/account")["lines"]],
                         [6000, -6000, 8000])
        self.assertEqual([row["status"] for row in self.ok("GET", f"/families/{family['id']}/enrolments")["enrolments"]],
                         ["moved", "offered", "active"])

    def test_cancelled_lesson(self):
        family, a = self.family("A")
        course = self.course()
        enrolment = self.enrol(a, course)["id"]
        cancelled = f"/courses/{course}/cancelled"
        self.assertEqual(self.ok("POST", cancelled, {"date": "2026-03-11", "reason": "Pool closed"})["cancelled"],
                         [{"date": "2026-03-11", "reason": "Pool closed"}])
        for code, day in (("already_cancelled", "2026-03-11"), ("invalid_date", "2026-03-12")):
            self.refused(code, "POST", cancelled, {"date": day, "reason": "x"})
        self.ok("DELETE", f"/enrolments/{enrolment}")
        lines = self.ok("GET", f"/families/{family['id']}/account")["lines"]
        self.assertEqual([(line["kind"], line["cents"]) for line in lines],
                         [("charge", 6000), ("credit", -1500), ("refund", -4500)])
        self.assertEqual(lines[1]["text"], "No lesson 2026-03-11: Pool closed")

    def test_unpaid_bills(self):
        family, a, b = self.family("A", "B")
        self.enrol(a, self.course(price_cents=12000))
        course = self.course(places=1)
        self.refused("pay_first", "POST", "/enrolments", {"child": b, "course": course}, token=family["token"])
        self.assertEqual(self.enrol(b, course)["status"], "active")

    def test_lessons_of_a_family(self):
        family, a = self.family("A")
        course = self.course()
        self.enrol(a, course)
        path = f"/families/{family['id']}/lessons"
        self.assertEqual(self.ok("GET", f"{path}?from=2026-03-05&to=2026-03-11", token=family["token"])["lessons"],
                         [{"date": "2026-03-11", "time": "16:30", "child": a, "course": course, "cancelled": False}])
        self.refused("invalid_to", "GET", f"{path}?from=2026-03-01&to=2026-05-02")
