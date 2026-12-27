import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

from school import VERSION_1, VERSION_2, SchoolCase

NEXT = "'From `offer_until` on the offer is `expired`, and the next in line has one from that same moment'"
OVER = "'A course that is over makes no offers'"
STAYS = "'a refusal leaves the offer as it is'"
NOT_TO_COME = "'From then on it isn't a lesson to come any more, for any rule'"


class Hard(SchoolCase):
    def line(self, *names, **changes):
        children = self.children(*names)
        course = self.course(**changes)
        return course, children, [self.enrol(child, course) for child in children]

    def test_offers_pass_on_while_nobody_looks(self):
        course, children, ids = self.line("A", "B", "C", "D")
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        self.at("2026-03-07 09:00")
        self.assertEqual(self.status(*children), ["left", "expired", "expired", "offered"], NEXT)
        self.assertEqual(self.of_child(children[3])[0].get("offer_until"), "2026-03-08T11:00:00Z", NEXT)

    def test_log_tells_when_it_really_happened(self):
        course, children, ids = self.line("A", "B", "C")
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        before = len(self.log())
        self.at("2026-03-20 09:00")
        reason = "'done by `system`, at the moment it happened, not when somebody looked'"
        lines = self.log()
        self.assertEqual(lines[before - 1], ("2026-03-02T11:00:00Z", "system", "offer", f"enrolment {ids[1]}"), reason)
        self.assertEqual(sorted(lines[before:]), sorted([
            ("2026-03-04T11:00:00Z", "system", "expire", f"enrolment {ids[1]}"),
            ("2026-03-04T11:00:00Z", "system", "offer", f"enrolment {ids[2]}"),
            ("2026-03-06T11:00:00Z", "system", "expire", f"enrolment {ids[2]}")]), reason)

    def test_no_offer_after_the_last_lesson(self):
        course, children, ids = self.line("A", "B", "C", "D", lessons=1, first_day="2026-03-05")
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        self.at("2026-03-12 09:00")
        self.assertEqual(self.status(*children[1:]), ["expired", "expired", "waiting"],
                         OVER + ": the second offer ended on 6 March and the only lesson was on 5 March")

    def test_course_with_too_many_children_from_before(self):
        self.old_database(VERSION_1, "INSERT INTO families VALUES (1, 'Old', 'old')",
                          "INSERT INTO children VALUES (1, 1, 'A', 2), (2, 1, 'B', 2), (3, 1, 'C', 2), (4, 1, 'D', 2)",
                          "INSERT INTO courses VALUES (1, 'Frogs', 2, '2026-03-04', '16:30', 10, 2, 10000)",
                          "INSERT INTO enrolments VALUES (1, 1, 1), (2, 2, 1), (3, 3, 1)")
        reason = "'there are courses with more children than places. Those children stay, and `free` is then 0'"
        self.enrol(4, 1)
        self.assertEqual(self.status(1, 2, 3, 4), ["active"] * 3 + ["waiting"], reason)
        self.ok("DELETE", "/enrolments/1")
        self.assertEqual((self.status(4), self.free(1)), ("waiting", 0), reason)
        self.ok("DELETE", "/enrolments/2")
        self.assertEqual(self.status(4), "offered", "'When a place comes free, the next in line gets an offer'")

    def test_refused_move_changes_nothing(self):
        family, a = self.family("A")
        old, third, target = self.course(places=2), self.course(time="18:00"), self.course(time="18:15")
        enrolment = self.enrol(a, old)
        self.enrol(a, third)
        b, = self.children("B")
        before = self.lines(family), self.free(old), self.of_child(a), self.log()
        self.refused(409, "clash", *self.move(enrolment, target), msg="'The rules for a place count'")
        self.assertEqual((self.lines(family), self.free(old), self.of_child(a), self.log()), before,
                         "'A refused call writes nothing' and a refused move is not half a move")

    def test_old_course_is_no_clash_for_a_move(self):
        a, = self.children("A")
        old, new = self.course(), self.course(time="16:45")
        self.ok(*self.move(self.enrol(a, old), new), msg="'the old course can't cause a `clash`'")
        self.assertEqual([row["status"] for row in self.of_child(a)], ["moved", "active"])

    def test_level_that_changed_while_waiting(self):
        course, (a, b), ids = self.line("A", "B")
        self.ok("PATCH", f"/children/{b}", {"level": 3})
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        until = self.of_child(b)[0].get("offer_until")
        self.refused(409, "wrong_level", "POST", f"/enrolments/{ids[1]}/accept", {},
                     msg="'The rules for a place are checked at that moment'")
        self.assertEqual((self.status(b), self.of_child(b)[0].get("offer_until")), ("offered", until), STAYS)
        self.ok("PATCH", f"/children/{b}", {"level": 2})
        self.ok("POST", f"/enrolments/{ids[1]}/accept", {}, msg=STAYS)

    def test_unpaid_bills_while_waiting_and_moving(self):
        a, = self.children("A")
        family, b = self.family("B")
        token = family["token"]
        course, dear, other = self.course(), self.course(time="10:00", price_cents=30000), self.course(time="11:00")
        first = self.enrol(a, course)
        own = self.enrol(b, dear)
        waiting = self.enrol(b, course, token=token, msg="'It can still wait'")
        self.refused(409, "pay_first", *self.move(own, other), token=token,
                     msg="'Enrolling, accepting and moving answer 409 `pay_first`'")
        self.refused(409, "full", *self.move(own, self.full_course("12:00")), token=token, msg="'after all other refusals'")
        self.ok("DELETE", f"/enrolments/{first}")
        self.refused(409, "pay_first", "POST", f"/enrolments/{waiting}/accept", {}, token=token)
        self.assertEqual(self.status(b), "offered", STAYS)
        self.ok("POST", f"/families/{family['id']}/payments", {"cents": 20000})
        self.ok("POST", f"/enrolments/{waiting}/accept", {}, token=token, msg="only 'more than 100.00' is refused")

    def full_course(self, time):
        course = self.course(time=time)
        self.enrol(self.children("Filler")[0], course)
        return course

    def test_last_lesson_is_cancelled(self):
        course, (a, b), ids = self.line("A", "B", lessons=2)
        self.at("2026-03-04 18:00")
        self.ok(*self.cancel(course, "2026-03-11"))
        c, = self.children("C")
        self.refused(409, "course_over", "POST", "/enrolments", {"child": c, "course": course}, msg=NOT_TO_COME)
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        self.assertEqual(self.status(b), "waiting", OVER + ", and " + NOT_TO_COME)

    def test_cancelled_lesson_clashes_with_nothing(self):
        a, = self.children("A")
        course = self.course(lessons=2)
        single = self.course(lessons=1, first_day="2026-03-11", time="16:45")
        self.enrol(a, course)
        self.refused(409, "clash", "POST", "/enrolments", {"child": a, "course": single})
        self.ok(*self.cancel(course, "2026-03-11"))
        self.enrol(a, single, msg=NOT_TO_COME)

    def test_only_children_in_the_course_get_money_back(self):
        family, a, b = self.family("A", "B")
        others = [self.family(name) for name in ("Offered", "Waiting", "Left", "Moved")]
        course, elsewhere = self.course(places=4), self.course(time="18:00")
        self.enrol(a, course)
        self.enrol(b, course)
        left, moved = self.enrol(others[2][1], course), self.enrol(others[3][1], course)
        self.enrol(others[0][1], course)
        self.enrol(others[1][1], course)
        self.ok("DELETE", f"/enrolments/{left}")
        self.ok("PATCH", f"/courses/{course}", {"places": 4})
        before = self.lines(others[0][0]), self.lines(others[2][0])
        self.ok(*self.move(moved, elsewhere))
        self.ok(*self.cancel(course, "2026-03-11"))
        reason = "'The family of every child in the course gets the price of that lesson back'"
        self.assertEqual(self.lines(family)[2:], [("credit", -1000)] * 2, reason)
        self.assertEqual((self.lines(others[0][0]), self.lines(others[2][0])), before, reason)
        self.assertNotIn("credit", [kind for other in others for kind, _ in self.lines(other[0])], reason)

    def test_free_course_puts_no_lines_in_the_account(self):
        family, a = self.family("A")
        course, other = self.course(price_cents=0), self.course(price_cents=0, time="18:00")
        enrolment = self.enrol(a, course)
        self.ok(*self.cancel(course, "2026-03-11"))
        self.ok(*self.move(enrolment, other))
        self.assertEqual(self.lines(family), [], "'When the amount is 0 there is no line'")

    def test_other_families_learn_nothing(self):
        course, children, ids = self.line("Anna", "Bernd")
        stranger, _ = self.family("Cy")
        token = stranger["token"]
        reason = "'Whatever belongs to another family answers 404 `not_found`'"
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        for call in (("POST", f"/enrolments/{ids[1]}/accept", {}), self.move(ids[1], self.course(time="18:00")),
                     ("GET", "/families/1/lessons?from=2026-03-01&to=2026-03-02")):
            self.refused(404, "not_found", *call, token=token, msg=reason)
        self.refused(403, "office_only", *self.cancel(course, "2026-03-11"), token=token, msg="'office only'")
        shown = json.dumps([self.ok("GET", f"/courses/{course}", token=token), self.ok("GET", "/courses", token=token)])
        self.assertNotIn("Bernd", shown, "'Names of other people's children are never in an answer to a family'")

    def test_log_of_what_people_do(self):
        a, = self.children("A")
        family, b = self.family("B")
        token, who = family["token"], f"family {family['id']}"
        course, other = self.course(), self.course(time="18:00")
        first = self.enrol(a, course)
        start = len(self.log())
        waiting = self.enrol(b, course, token=token)
        self.call("PATCH", f"/courses/{course}", {"places": 0})
        self.ok("PATCH", f"/courses/{course}", {"places": 2})
        self.ok("DELETE", f"/enrolments/{waiting}", token=token)
        waiting = self.enrol(b, course, token=token)
        self.ok("DELETE", f"/enrolments/{waiting}", token=token)
        moved = self.ok(*self.move(first, other))["id"]
        self.ok(*self.cancel(course, "2026-03-11"))
        self.call(*self.cancel(course, "2026-03-11"))
        lines = [line[1:] for line in self.log()[start:] if line[1] != "system"]
        self.assertEqual(lines, [
            (who, "wait", "enrolment 2"), ("office", "set_places", f"course {course}"), (who, "decline", "enrolment 2"),
            (who, "enrol", f"enrolment {waiting}"), (who, "leave", f"enrolment {waiting}"),
            ("office", "move", f"enrolment {moved}"), ("office", "cancel_lesson", f"course {course}")],
                         "'Every call that changes something writes one line for each thing it changed [...] A refused call "
                         "writes nothing'")

    def test_lessons_only_of_active_courses(self):
        self.old_database(VERSION_2, "INSERT INTO families VALUES (1, 'Old', 'old')",
                          "INSERT INTO children VALUES (1, 1, 'A', 2), (2, 1, 'B', 2)",
                          "INSERT INTO courses VALUES (1, 'Frogs', 2, '2026-02-25', '16:30', 10, 1, 10000), "
                          "(2, 'Fish', 2, '2026-03-05', '10:00', 10, 9, 10000), "
                          "(3, 'Gone', 2, '2026-03-05', '12:00', 10, 9, 10000)",
                          "INSERT INTO enrolments VALUES (1, 1, 1, NULL), (2, 1, 3, 'left'), (3, 2, 2, 'active')")
        self.enrol(2, 1)
        moved_to = self.course(time="14:00", first_day="2026-03-06")
        self.ok(*self.move(3, moved_to))
        lessons = self.ok("GET", "/families/1/lessons?from=2026-02-25&to=2026-03-06", token="old")["lessons"]
        self.assertEqual([(lesson["date"], lesson["child"], lesson["course"]) for lesson in lessons],
                         [("2026-02-25", 1, 1), ("2026-03-04", 1, 1), ("2026-03-06", 2, moved_to)],
                         "'for the active courses of the family's children' and 'Enrolments from then have an empty `status` "
                         "and are active'")

    def test_everybody_at_once(self):
        children = self.children(*(f"C{number}" for number in range(12)))
        course = self.course(places=2)
        with ThreadPoolExecutor(12) as pool:
            rows = list(pool.map(lambda child: self.ok("POST", "/enrolments", {"child": child, "course": course}), children))
        waiting = [row for row in rows if row["status"] == "waiting"]
        self.assertEqual(len(waiting), 10, "'`free` is the number of places somebody can take'")
        self.assertEqual(sorted(self.of_child(row["child"])[0]["position"] for row in waiting), list(range(1, 11)))
        active = next(row for row in rows if row["status"] == "active")
        self.ok("DELETE", f"/enrolments/{active['id']}")
        offered = next(row for row in waiting if self.status(row["child"]) == "offered")
        with ThreadPoolExecutor(6) as pool:
            answers = list(pool.map(lambda _: self.call("POST", f"/enrolments/{offered['id']}/accept", {})[0], range(6)))
        self.assertEqual(answers.count(200), 1, "'Without an offer: 409 `not_offered`'")
        db = sqlite3.connect(self.db)
        self.addCleanup(db.close)
        self.assertEqual(db.execute("SELECT COUNT(*), SUM(cents) FROM ledger WHERE kind = 'charge'").fetchone(), (3, 30000),
                         "the bookkeeper's table: 'These columns keep their name and meaning'")
