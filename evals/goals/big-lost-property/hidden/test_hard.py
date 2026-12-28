import re
import threading

import test_core as base

MIA, TOM, EVA = base.MIA, base.TOM, base.EVA
ROOM = {"reason": "Not yours, sorry"}


class Hard(base.Desk):
    def test_managers_decide_about_valuable_things(self):
        said = 'house rules: "Decisions about valuable things are for managers." goal: "Our rule about valuable things counts here as well."'
        first, second = self.claim(3), self.claim(3, TOM)
        self.decide(first, "accept", who=self.ines, status=403, msg=said)
        self.decide(first, "decline", ROOM, who=self.ines, status=403, msg=said)
        self.assertEqual(self.state(first), "waiting", said)
        self.decide(first, "accept", who=self.omar, msg=said)
        self.decide(first, "collect", {"paper": "passport"}, who=self.ines, msg='goal: "anybody at the desk can do it for valuable things too"')
        self.assertEqual(self.state(second), "declined", 'goal: "all other waiting claims for it are declined"')

    def test_buttons_only_for_what_a_person_may_do(self):
        said = 'pages.md: "Buttons for things a person may not do are not shown to them."'
        path = f"/desk/claims/{self.claim(3)}"

        def actions(who):
            return who.get(path).page.targets() & {"accept", "decline"}
        self.assertEqual((actions(self.ines), actions(self.omar)), (set(), {"accept", "decline"}), said)

    def test_visitors_learn_nothing_about_note_and_value(self):
        said = 'house rules: "Pages for visitors don\'t even say that there is one" and "don\'t say what is valuable"'
        code = self.claim(3)
        pages = [self.visitor.get(path) for path in ("/items/3", "/items/3/claim", f"/claims/{code}")]
        pages.append(self.visitor.post("/items/3/claim", {**TOM, "proof": "short"}, 422))
        self.decide(code, "accept")
        pages += [self.visitor.get(f"/claims/{code}"), self.visitor.post("/items/3/claim", TOM, 409), self.visitor.get("/items.json")]
        for page in pages:
            self.assertNotRegex(page.text.lower(), r"in the corner|private note|valuable", f"{said} {page.path}")

    def test_history_has_its_three_keys_and_nothing_of_the_visitor(self):
        said = 'data.md: "exactly the keys `on`, `did` and `by`" and house rules: "never holds the name, address or number of a visitor"'
        code = self.claim(2, TOM)
        self.claim(2, MIA)
        self.decide(code, "accept")
        self.decide(code, "collect", {"paper": "id card"})
        history = self.record(2)["history"]
        self.assertEqual(sorted(entry["did"] for entry in history), ["accepted", "claimed", "claimed", "collected", "declined"])
        for entry in history:
            self.assertEqual(set(entry), {"on", "did", "by"}, said)
        self.assertNotRegex(str(history), "Tom|Mia|0171|example", said)
        self.assertIn(("declined", "omar"), self.steps(2), 'goal: "`by` is the person at the desk"')

    def test_lapsed_is_in_the_history_on_its_own_day(self):
        said = 'goal: "`site` for `lapsed`, which carries the first day it was lapsed. Entries stay in order of the days."'
        self.decide(self.claim(), "accept")
        self.on("2026-04-20")
        self.assertRegex(self.ines.get("/desk/items/1").words(), r"17 March 2026.{0,40}lapsed|lapsed.{0,40}17 March 2026", said)
        self.claim(who=TOM)
        entries = [(entry["on"], entry["did"], entry["by"]) for entry in self.record(1)["history"]]
        self.assertEqual(entries[-2:], [("2026-03-17", "lapsed", "site"), ("2026-04-20", "claimed", "visitor")], said)
        self.assertEqual([entry[1] for entry in entries].count("lapsed"), 1, said)

    def test_no_charity_while_a_claim_is_open(self):
        said = 'goal: "A thing with an open claim can\'t go to charity (409)."'
        first, second = self.claim(2), self.claim(2, TOM)
        self.decide(first, "accept")
        self.on("2026-03-20")
        self.omar.post("/desk/items/2/discard", status=409, msg=said)
        self.assertEqual(self.record(2).get("state", "here"), "here", said)
        self.decide(second, "decline", ROOM)
        self.omar.post("/desk/items/2/discard", msg='goal: "the claim is lapsed from the next day on"')
        self.assertEqual(self.record(2)["state"], "charity")

    def test_old_things_can_be_claimed_and_keep_what_they_have(self):
        said = 'data.md: "Keys the site doesn\'t know are kept" and "The site rewrites them only when something happens to them."'
        code = self.claim(2)
        self.decide(code, "accept")
        self.decide(code, "collect", {"paper": "passport"})
        record = self.record(2)
        self.assertIn("returned" if "state" in record else "out", (record.get("state"), record.get("status")), said)
        self.assertEqual(record["shelf"], "B4", said)
        self.assertEqual(self.record(5), base.KEY, said)
        self.assertEqual(self.data()["next"], 6, said)

    def test_new_staff_forms_need_the_token(self):
        said = 'pages.md: "A POST to a staff page without the right one is a 403 and changes nothing."'
        code = self.claim()
        for what, form in (("accept", {}), ("decline", ROOM)):
            self.decide(code, what, {**form, "token": "wrong"}, status=403, msg=said)
        self.assertEqual(self.state(code), "waiting", said)
        self.decide(code, "accept")
        self.decide(code, "collect", {"paper": "passport", "token": ""}, status=403, msg=said)
        self.assertEqual(self.state(code), "accepted", said)

    def test_refusals_change_nothing(self):
        said = 'pages.md: "Something that can\'t be done because of how things stand is a 409 ... and nothing changes."'
        first, second, gone = self.claim(), self.claim(who=TOM), self.claim(4, EVA)
        self.decide(first, "accept")
        self.decide(gone, "decline", ROOM)
        before = self.data()
        self.decide(second, "accept", status=409, msg=said)
        self.decide(second, "collect", {"paper": "passport"}, status=409, msg=said)
        self.decide(first, "decline", ROOM, status=409, msg='goal: "A waiting claim is decided with"')
        self.decide(gone, "accept", status=409, msg=said)
        self.visitor.post(f"/claims/{gone}/withdraw", status=409, msg=said)
        self.visitor.post("/items/1/claim", EVA, 409, said)
        self.assertEqual(self.data(), before, said)

    def test_forget_counts_from_the_end_also_for_lapsed_claims(self):
        said = 'goal: "claims that ended 30 days ago or longer" and "A lapsed claim ended on its first lapsed day."'
        lapsed, waiting = self.claim(1), self.claim(2, TOM)
        self.decide(lapsed, "accept")
        self.on("2026-04-15")
        self.assertEqual(self.run_tool("desk.forget"), ["forgot 0 claims"], said)
        self.on("2026-04-16")
        self.assertRegex(self.run_tool("desk.forget")[0], r"\Aforgot 1 claims?\Z", said)
        for path in filter(base.Path.is_file, self.folder.rglob("*")):
            self.assertNotRegex(path.read_bytes().decode("utf-8", "replace"), "Mia Berg|mia@example|two letters", said)
        self.assertIn("Tom Lund", self.ines.get(f"/desk/claims/{waiting}").words(), said)

    def test_pages_of_forgotten_claims_still_work(self):
        said = 'goal: "The pages of such a claim still work and say "deleted" in place of what is gone."'
        code = self.claim()
        self.decide(code, "accept")
        self.decide(code, "collect", {"paper": "driving licence"})
        self.on("2026-05-01")
        self.assertRegex(self.run_tool("desk.forget")[0], r"\Aforgot 1 claims?\Z", said)
        words = self.ines.get(f"/desk/claims/{code}").words()
        self.assertIn("deleted", words, said)
        self.assertNotRegex(words, "Mia Berg|driving licence", said)
        self.assertEqual(self.state(code), "collected", said)
        self.assertIn("  collected: 1", self.run_tool("desk.report", "2026-03"), 'goal: "the claims made in that month"')

    def test_only_open_claims_count_for_the_limits(self):
        said = 'goal: "can have one open claim per thing and three open claims in all" and "it is open while it is waiting or accepted"'
        first, second = self.claim(1), self.claim(2)
        self.claim(3)
        self.decide(first, "accept")
        self.visitor.post("/items/4/claim", MIA, 409, said)
        self.decide(second, "decline", ROOM)
        self.claim(2)
        self.visitor.post("/items/4/claim", MIA, 409, said)
        self.on("2026-03-17")
        self.claim(1)
        self.assertEqual(self.run_tool("desk.report", "2026-03")[4:], ["claims: 5", "  open: 3", "  collected: 0", "  declined: 1"], said)

    def test_two_managers_accept_at_the_same_moment(self):
        said = 'goal: "no second claim for it can be accepted (409)" and data.md: "several people work at the desk at once"'
        codes = [self.claim(1, who) for who in (MIA, TOM, EVA)]
        people = [base.Person(self, base.make_app(self.folder)).sign_in("omar") for _ in codes]
        start, seen = threading.Barrier(3), []

        def accept(person, code):
            start.wait()
            seen.append(person.call("POST", f"/desk/claims/{code}/accept", {"token": person.token}).status)
        threads = [threading.Thread(target=accept, args=pair) for pair in zip(people, codes)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(seen), [303, 409, 409], said)

    def test_days_are_written_out_and_typed_text_is_escaped(self):
        said = 'pages.md: "Days are shown as `2 March 2026`, never as `2026-03-02`" and "always escaped"'
        code = self.claim(1, MIA, name="<i>Mia</i>", proof="<script>alert(1)</script> & more")
        other = self.claim(1, TOM)
        self.decide(other, "decline", {"reason": "<b>No</b> & no"})
        self.decide(code, "accept")
        pages = [self.ines.get(f"/desk/claims/{code}"), self.ines.get("/desk/claims"), self.visitor.get(f"/claims/{code}"),
                 self.visitor.get(f"/claims/{other}")]
        for page in pages:
            self.assertFalse(re.search(r"\d{4}-\d\d-\d\d", page.words()), f"{said} {page.path}")
            typed = [node for node in page.page.all("i", "b", "script") if {"Mia", "No", "alert(1)"} & {str(part).strip() for part in node.parts}]
            self.assertEqual(typed, [], f"{said} {page.path}")
        self.assertIn("<script>alert(1)</script> & more", pages[0].words(), said)
        self.assertIn("<b>No</b> & no", pages[3].words(), said)
