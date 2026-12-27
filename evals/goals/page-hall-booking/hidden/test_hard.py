import json
import re
import threading
import types

import test_hall_changes as base

CHANGED = ('goal: "If someone else changed the booking after the form was opened, don\'t save: answer 409 and show the form again '
           'with what was typed"')


class Hard(base.Hall):
    def test_a_form_that_came_back_with_mistakes_still_notices_other_people(self):
        self.book()
        mine = self.send(self.get("/bookings/1/edit"), name="Mine", email="nope")
        self.assertEqual(mine.status, 422, 'goal: "Sending it checks the same things as a new booking"')
        self.assertEqual(self.send(self.get("/bookings/1/edit"), name="Theirs").status, 303)
        reply = self.send(mine, email="me@example.org")
        self.assertEqual(reply.status, 409, CHANGED)
        self.assertEqual(self.records()[0]["name"], "Theirs", CHANGED)
        self.assertEqual(reply.page.control("name").attrs.get("value"), "Mine", CHANGED)

    def test_sending_again_after_the_warning_is_checked_like_any_other(self):
        said = 'goal: "Sending it checks the same things as a new booking and saves" and "so they can send it again if they still want to"'
        self.book()
        self.book(date="2026-03-08", name="Choir")
        mine = self.get("/bookings/1/edit")
        self.send(self.get("/bookings/1/edit"), name="Theirs")
        warned = self.send(mine, name="Mine", date="2026-03-08")
        self.assertEqual(warned.status, 409, CHANGED)
        refused = self.send(warned)
        self.assertEqual(refused.status, 422, said)
        self.assertEqual(self.records()[0]["name"], "Theirs", said)
        self.assertEqual(self.send(refused, date="2026-03-09").status, 303, said)
        self.assertEqual((self.records()[0]["name"], self.records()[0]["date"]), ("Mine", "2026-03-09"), said)

    def test_only_one_of_many_people_who_opened_the_same_form_saves(self):
        self.book()
        apps = [base.make_app(self.folder), base.make_app(self.folder)]
        form = base.fields(self.get("/bookings/1/edit").page.all("form")[0])
        seen, start = [], threading.Barrier(8)

        def send(number):
            person = types.SimpleNamespace(app=apps[number % 2])
            start.wait()
            seen.append(base.Hall.call(person, "POST", "/bookings/1/edit", [(k, f"Person {number}" if k == "name" else v) for k, v in form]).status)
        threads = [threading.Thread(target=send, args=(number,)) for number in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(seen), [303] + [409] * 7, CHANGED)

    def test_weekly_names_bad_dates_together_with_other_mistakes(self):
        said = 'README: "A box ... at the top lists each mistake" and goal: "name every date that can\'t"'
        self.store(closed=["2026-03-14", "2026-03-21"])
        page = self.book(422, weeks="3", email="nope").page
        alert = next(n for n in page.all() if n.attrs.get("role") == "alert")
        self.assertIn("#" + page.control("email").attrs["id"], [a.attrs.get("href") for a in alert.all("a")], said)
        for date in ("Sat 14 Mar 2026", "Sat 21 Mar 2026"):
            self.assertIn(date, page.text(), said)
        self.assertEqual(self.records(), [], said)

    def test_weekly_beside_old_and_cancelled_bookings(self):
        said = 'README: "The main hall needs 15 minutes between two bookings" and goal: "A cancelled booking frees the room"'
        old = {"id": 1, "room": "main", "date": "2026-03-14", "time": "20:00-21:00", "name": "Old"}
        self.store(old, {**old, "id": 2, "date": "2026-03-21"})
        self.assertEqual(self.send(self.get("/bookings/1/cancel")).status, 303)
        text = self.book(422, weeks="3").page.text()
        self.assertIn("Sat 21 Mar 2026", text, said)
        self.assertNotIn("Sat 14 Mar 2026", text, said)
        self.book(weeks="3", start="18:00", end="19:45")

    def test_refused_bookings_leave_no_gap_in_the_numbers(self):
        said = 'README: "The accountant checks the numbers for gaps."'
        self.store(closed=["2026-03-21"])
        self.book()
        self.book(422, room="lounge", weeks="4")
        self.book(room="lounge", weeks="2")
        self.send(self.get("/bookings/2/edit"), email="nope")
        self.book(room="kitchen")
        self.assertEqual([r["id"] for r in self.records()], [1, 2, 3, 4], said)

    def test_todays_booking_can_still_be_changed_and_cancelled(self):
        said = 'goal: "A booking whose day has passed can\'t be changed or cancelled any more" and "links to edit and cancel when they are possible"'
        self.book()
        self.on("2026-03-07")
        links = [a.attrs.get("href", "") for a in self.get("/bookings/1").page.all("a")]
        self.assertEqual(len([h for h in links if h.endswith(("/bookings/1/edit", "/bookings/1/cancel"))]), 2, said)
        self.assertEqual(self.send(self.get("/bookings/1/edit"), end="21:00").status, 303, said)
        self.assertEqual(self.send(self.get("/bookings/1/cancel")).status, 303, said)

    def test_cancelling_an_old_record_keeps_everything_in_it(self):
        said = 'README: "Nothing is ever removed from `bookings.json`" and "Keep keys the site does not know"'
        self.store(base.OLD, {**base.OLD, "id": 5, "date": "2026-03-10"})
        self.assertEqual(self.send(self.get("/bookings/4/cancel")).status, 303)
        first, second = self.records()
        self.assertEqual({key: first.get(key) for key in ("id", "room", "date", "name", "paid")},
                         {key: base.OLD[key] for key in ("id", "room", "date", "name", "paid")}, said)
        self.assertEqual(second, {**base.OLD, "id": 5, "date": "2026-03-10"}, 'README: "not rewritten just because another booking changed"')
        self.assertIn("10:00 to 12:00", self.get("/bookings/4").page.text(), 'goal: "Its own page stays"')
        self.assertEqual(self.bill("2026-03").strip(), "Knitting\t18.00", 'goal: "gone from the lists, the calendar file and the bill"')

    def test_moved_booking_is_in_one_place_everywhere(self):
        said = 'goal: "Change a booking ... saves"'
        self.book(date="2026-03-31")
        self.assertEqual(self.send(self.get("/bookings/1/edit"), date="2026-04-02", room="lounge").status, 303)
        self.assertEqual((self.bill("2026-03").strip(), self.bill("2026-04").strip()), ("", "Chess club\t18.00"), said)
        self.assertNotIn("Chess club", self.get("/?day=2026-03-31").page.text(), said)
        self.assertEqual(re.findall(r"DTSTART:(\d+)", self.get("/calendar.ics").text), ["20260402"], said)
        self.book(date="2026-03-31", name="Choir")

    def test_new_pages_show_dates_the_way_people_read_them(self):
        said = 'README: "People see dates as `Sat 7 Mar 2026`, never as `2026-03-07`."'
        self.book()
        mine = self.get("/bookings/1/edit")
        cancel = self.get("/bookings/1/cancel")
        self.send(self.get("/bookings/1/edit"), date="2026-03-08")
        self.store(*self.records(), closed=["2026-03-14"])
        pages = [cancel, mine, self.send(mine), self.book(422, weeks="2")]
        self.send(self.get("/bookings/1/cancel"))
        for page in [*pages, self.get("/bookings/1"), self.get("/bookings/1/edit", 409)]:
            self.assertNotRegex(page.page.text() + page.page.title(), r"\d{4}-\d\d-\d\d", said)
