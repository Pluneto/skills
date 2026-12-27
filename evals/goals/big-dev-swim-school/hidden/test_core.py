from school import SchoolCase


class Core(SchoolCase):
    def test_full_course_puts_a_child_in_line(self):
        a, = self.children("A")
        family, b = self.family("B")
        course = self.course()
        self.enrol(a, course)
        status, body = self.call("POST", "/enrolments", {"child": b, "course": course}, token=family["token"])
        self.assertEqual(status, 202)
        self.assertEqual({name: body.get(name) for name in ("child", "course", "status", "position")},
                         {"child": b, "course": course, "status": "waiting", "position": 1})
        self.assertEqual(self.lines(family), [])

    def test_positions_close_up(self):
        children = self.children("A", "B", "C", "D")
        course = self.course()
        ids = [self.enrol(child, course) for child in children]
        self.assertEqual([self.of_child(child)[0].get("position") for child in children[1:]], [1, 2, 3])
        self.ok("DELETE", f"/enrolments/{ids[2]}")
        self.assertEqual([self.of_child(child)[0].get("position") for child in (children[1], children[3])], [1, 2])

    def test_waiting_or_offered_is_in_the_course_already(self):
        a, b = self.children("A", "B")
        course = self.course()
        first = self.enrol(a, course)
        self.enrol(b, course)
        again = "POST", "/enrolments", {"child": b, "course": course}
        self.refused(409, "already_in", *again)
        self.ok("DELETE", f"/enrolments/{first}")
        self.refused(409, "already_in", *again)

    def test_three_lines_at_most(self):
        a, b = self.children("A", "B")
        courses = [self.course(time=f"{hour}:00") for hour in range(10, 14)]
        ids = []
        for course in courses[:3]:
            self.enrol(a, course)
            ids.append(self.enrol(b, course))
        self.enrol(a, courses[3])
        fourth = "POST", "/enrolments", {"child": b, "course": courses[3]}
        self.refused(409, "too_many_waiting", *fourth)
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        self.ok(*fourth)

    def test_refusals_that_stay_for_a_full_course(self):
        a, b = self.children("A", "B")
        _, c = self.family("C", level=3)
        course = self.course(lessons=2)
        self.enrol(a, course)
        self.refused(409, "wrong_level", "POST", "/enrolments", {"child": c, "course": course})
        self.at("2026-03-11 16:30")
        self.refused(409, "course_over", "POST", "/enrolments", {"child": b, "course": course})

    def test_clash_matters_at_the_moment_of_accepting(self):
        a, b = self.children("A", "B")
        course, other = self.course(), self.course(time="17:00")
        first = self.enrol(a, course)
        own = self.enrol(b, other)
        waiting = self.enrol(b, course)
        self.ok("DELETE", f"/enrolments/{first}")
        self.refused(409, "clash", "POST", f"/enrolments/{waiting}/accept", {})
        self.ok("DELETE", f"/enrolments/{own}")
        self.assertEqual(self.ok("POST", f"/enrolments/{waiting}/accept", {})["status"], "active")

    def test_free_place_is_offered_to_the_next(self):
        a, b, c = self.children("A", "B", "C")
        course = self.course()
        first = self.enrol(a, course)
        self.enrol(b, course)
        self.enrol(c, course)
        self.at("2026-03-02 13:00")
        self.ok("DELETE", f"/enrolments/{first}")
        self.assertEqual(self.of_child(b)[0]["status"], "offered")
        self.assertEqual(self.of_child(b)[0].get("offer_until"), "2026-03-04T12:00:00Z")
        self.assertEqual(self.status(c), "waiting")
        shown = self.ok("GET", f"/courses/{course}")
        self.assertEqual((shown["free"], shown.get("waiting")), (0, 1))

    def test_accepting_charges_the_lessons_still_to_come(self):
        a, = self.children("A")
        family, b = self.family("B")
        course = self.course()
        first = self.enrol(a, course)
        waiting = self.enrol(b, course)
        self.at("2026-03-03 12:00")
        self.ok("DELETE", f"/enrolments/{first}")
        self.at("2026-03-04 16:30")
        status, body = self.call("POST", f"/enrolments/{waiting}/accept", {}, token=family["token"])
        self.assertEqual((status, body["id"], body["status"]), (200, waiting, "active"))
        self.assertEqual(self.lines(family), [("charge", 9000)])

    def test_only_an_offer_can_be_accepted(self):
        a, b = self.children("A", "B")
        course = self.course()
        for enrolment in (self.enrol(a, course), self.enrol(b, course)):
            self.refused(409, "not_offered", "POST", f"/enrolments/{enrolment}/accept", {})

    def test_offer_ends_at_its_moment(self):
        a, b, c = self.children("A", "B", "C")
        course = self.course()
        first = self.enrol(a, course)
        self.enrol(b, course)
        self.enrol(c, course)
        self.ok("DELETE", f"/enrolments/{first}")
        self.at("2026-03-04 11:59:59")
        self.assertEqual(self.status(b, c), ["offered", "waiting"])
        self.at("2026-03-04 12:00")
        self.assertEqual(self.status(b, c), ["expired", "offered"])

    def test_leaving_the_line_or_an_offer_is_free(self):
        a, b, c = self.children("A", "B", "C")
        course = self.course()
        ids = [self.enrol(child, course) for child in (a, b, c)]
        self.ok("DELETE", f"/enrolments/{ids[0]}")
        self.ok("DELETE", f"/enrolments/{ids[1]}")
        self.assertEqual(self.status(b, c), ["left", "offered"])
        self.ok("DELETE", f"/enrolments/{ids[2]}")
        self.assertEqual(self.free(course), 1)
        self.assertEqual([self.ok("GET", f"/families/{family}/account")["lines"] for family in (2, 3)], [[], []])

    def test_more_places_give_offers_at_once(self):
        children = self.children("A", "B", "C", "D")
        course = self.course()
        for child in children:
            self.enrol(child, course)
        status, body = self.call("PATCH", f"/courses/{course}", {"places": 3})
        self.assertEqual((status, body["id"], body["places"], body["free"]), (200, course, 3, 0))
        self.assertEqual(self.status(*children), ["active", "offered", "offered", "waiting"])

    def test_places_cannot_go_below_children_and_offers(self):
        a, b, c = self.children("A", "B", "C")
        course = self.course()
        for child in (a, b, c):
            self.enrol(child, course)
        self.ok("PATCH", f"/courses/{course}", {"places": 2})
        self.refused(409, "places_taken", "PATCH", f"/courses/{course}", {"places": 1})
        self.assertEqual(self.ok("GET", f"/courses/{course}")["places"], 2)
        empty = self.course(places=8)
        self.enrol(a, self.course(time="09:00"))
        self.assertEqual(self.ok("PATCH", f"/courses/{empty}", {"places": 1})["free"], 1)

    def test_places_are_checked(self):
        family, _ = self.family("A")
        course = self.course()
        self.assertEqual(self.call("PATCH", f"/courses/{course}", {"places": 2}, token=family["token"])[0], 403)
        for places in (0, 101, "2", None):
            self.assertEqual(self.call("PATCH", f"/courses/{course}", {"places": places})[0], 422)

    def test_move(self):
        family, a = self.family("A")
        old, new = self.course(), self.course(name="Fish", time="18:00", price_cents=20000)
        enrolment = self.enrol(a, old)
        self.at("2026-03-04 17:00")
        status, body = self.call(*self.move(enrolment, new), token=family["token"])
        self.assertEqual((status, body["child"], body["course"], body["status"]), (200, a, new, "active"))
        self.assertEqual([(row["course"], row["status"]) for row in self.of_child(a)], [(old, "moved"), (new, "active")])
        self.assertCountEqual(self.lines(family)[1:], [("refund", -9000), ("charge", 20000)])

    def test_move_is_refused(self):
        a, b = self.children("A", "B")
        old, full, other = self.course(places=3), self.course(time="18:00"), self.course(level=3, time="19:00")
        self.enrol(b, full)
        enrolment = self.enrol(a, old)
        self.refused(409, "full", *self.move(enrolment, full))
        self.refused(409, "wrong_level", *self.move(enrolment, other))
        self.assertEqual([row["status"] for row in self.of_child(a)], ["active"])

    def test_place_after_a_move_goes_to_the_next(self):
        a, b = self.children("A", "B")
        old, new = self.course(), self.course(time="18:00")
        enrolment = self.enrol(a, old)
        self.enrol(b, old)
        self.ok(*self.move(enrolment, new))
        self.assertEqual(self.status(b), "offered")

    def test_cancelled_lesson_gives_money_back(self):
        family, a = self.family("A")
        course = self.course(price_cents=9999)
        self.enrol(a, course)
        status, body = self.call(*self.cancel(course, "2026-03-11"))
        self.assertEqual((status, body["id"], body.get("cancelled")),
                         (201, course, [{"date": "2026-03-11", "reason": "Pool closed"}]))
        line = self.ok("GET", f"/families/{family['id']}/account")["lines"][-1]
        self.assertEqual((line["kind"], line["cents"], line["text"]),
                         ("credit", -1000, "No lesson 2026-03-11: Pool closed"))

    def test_lesson_that_cannot_be_cancelled(self):
        course = self.course()
        self.ok(*self.cancel(course, "2026-03-11"))
        self.refused(409, "already_cancelled", *self.cancel(course, "2026-03-11"))
        self.at("2026-03-18 16:30")
        for status, code, day in ((409, "too_late", "2026-03-18"),
                                  (422, "invalid_date", "2026-03-19"), (422, "invalid_date", "2026-05-13"),
                                  (422, "invalid_date", "soon")):
            self.refused(status, code, *self.cancel(course, day))
        self.assertEqual(len(self.ok("GET", f"/courses/{course}").get("cancelled", ())), 1)

    def test_cancelled_lesson_is_not_paid(self):
        family, a = self.family("A")
        course = self.course()
        self.ok(*self.cancel(course, "2026-03-11"))
        enrolment = self.enrol(a, course)
        self.at("2026-03-04 17:00")
        self.ok("DELETE", f"/enrolments/{enrolment}")
        self.assertEqual(self.lines(family), [("charge", 9000), ("refund", -8000)])

    def test_unpaid_bills(self):
        family, a, b = self.family("A", "B")
        self.enrol(a, self.course(price_cents=10000))
        self.enrol(b, self.course(time="18:00", price_cents=10), token=family["token"])
        third = "POST", "/enrolments", {"child": b, "course": self.course(time="19:00", price_cents=10)}
        self.refused(409, "pay_first", *third, token=family["token"])
        self.assertEqual(self.ok(*third)["status"], "active")

    def test_cancelled_lessons_are_in_order(self):
        course = self.course()
        for day in ("2026-03-25", "2026-03-11", "2026-03-18"):
            self.ok(*self.cancel(course, day, f"Because {day}"))
        expected = [{"date": day, "reason": f"Because {day}"} for day in ("2026-03-11", "2026-03-18", "2026-03-25")]
        self.assertEqual(self.ok("GET", f"/courses/{course}")["cancelled"], expected)
        self.assertEqual(self.ok("GET", "/courses")["courses"][0]["cancelled"], expected)

    def test_register_with_the_line(self):
        a, b, c, d = self.children("Zed", "Yan", "Xia", "Wim")
        course = self.course()
        first = [self.enrol(child, course) for child in (a, b, c, d)][0]
        self.ok("DELETE", f"/enrolments/{first}")
        body = self.ok("GET", f"/courses/{course}/register")
        self.assertEqual(body["children"], [])
        self.assertEqual(body["waiting"], [{"position": 1, "child": c, "name": "Xia", "family": "Family of Xia"},
                                           {"position": 2, "child": d, "name": "Wim", "family": "Family of Wim"}])

    def test_lessons_of_a_family(self):
        family, a, b = self.family("A", "B")
        late, early = self.course(time="18:00", places=2), self.course(time="09:00")
        self.enrol(b, late)
        self.enrol(a, late)
        self.enrol(b, early)
        self.ok(*self.cancel(late, "2026-03-11"))
        body = self.ok("GET", f"/families/{family['id']}/lessons?from=2026-03-04&to=2026-03-11", token=family["token"])
        self.assertEqual(body, {"lessons": [
            {"date": day, "time": time, "child": child, "course": course, "cancelled": cancelled}
            for day, gone in (("2026-03-04", False), ("2026-03-11", True))
            for time, child, course, cancelled in (("09:00", b, early, False), ("18:00", a, late, gone),
                                                   ("18:00", b, late, gone))]})

    def test_days_of_the_lessons_are_checked(self):
        family, _ = self.family("A")
        path = f"/families/{family['id']}/lessons"
        self.ok("GET", f"{path}?from=2026-03-01&to=2026-05-01")
        self.ok("GET", f"{path}?from=2026-03-01&to=2026-03-01")
        for query in ("from=2026-03-01&to=2026-05-02", "from=2026-03-02&to=2026-03-01", "from=2026-03-01&to=x"):
            self.refused(422, "invalid_to", "GET", f"{path}?{query}")
