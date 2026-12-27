import json
import threading

import test_survey_steps as base

ask = base.ask
ONCE = 'goal: "Tapping "Send" twice, or going back in the browser and sending the same questionnaire again, counts once."'


def form(*sections):
    return {"title": "Visit", "sections": [{"title": f"Part {n}", "questions": list(questions)} for n, questions in enumerate(sections, 1)]}


class Hard(base.Survey):
    def again(self, visitor, page, path, words="Send"):
        visitor.page, visitor.path, visitor.edits = page, path, {}
        return visitor.press(words)

    def review(self):
        return self.start("Bus").press("Next")

    def test_ids_of_any_shape_keep_working(self):
        said = 'README: "Each question has a unique `id`" and goal: "Form files without `show_if` must keep working."'
        ids = [":parking", "_step", "at", "go", "q-1", "q-q-1", "ticket", "a b", 'say "hi"', "a&b", "1", "Größe", "x[]", "__page"]
        try:
            self.use(form(*[[ask(name, f"Question {n:02}?")] for n, name in enumerate(ids)]))
        except base.FormError as error:
            self.fail(f"{said} {error}")
        visitor = self.visitor()
        for n in range(len(ids)):
            visitor.fill(f"Question {n:02}?", f"answer {n}").press("Next")
        visitor.press("Send")
        row = self.rows()[0]
        self.assertEqual({name: row.get(name) for name in ids}, {name: f"answer {n}" for n, name in enumerate(ids)}, said)

    def test_going_back_and_changing_something_after_send_counts_once(self):
        visitor = self.review()
        page, path = visitor.page, visitor.path
        visitor.press("Send")
        self.again(visitor, page, path, "Back")
        if visitor.find("Best moment?"):
            visitor.fill("Best moment?", "Second thoughts").press("Next").press("Send")
        self.assertEqual(len(self.rows()), 1, ONCE)

    def test_two_taps_at_the_same_moment_count_once(self):
        first, second = self.review(), self.visitor()
        second.page, second.path = first.page, first.path
        start = threading.Barrier(2)

        def tap(visitor):
            start.wait()
            visitor.press("Send")
        threads = [threading.Thread(target=tap, args=(visitor,)) for visitor in (first, second)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(self.rows()), 1, ONCE)

    def test_wrong_answer_to_a_question_that_no_longer_applies_is_no_obstacle(self):
        said = 'goal: "\"Back\" never complains and keeps what was filled in" and "what they answered there must not reach the answers file"'
        self.use(form([ask("travel", "How did you travel?", "one", options=["Car", "Bus"])],
                      [ask("fee", "What did parking cost?", "number", min=1, max=20, required=True, show_if={"question": "travel", "is": ["Car"]})],
                      [ask("best", "Best moment?")]))
        visitor = self.visitor().fill("How did you travel?", "Car").press("Next").fill("What did parking cost?", "lots").press("Back")
        visitor.fill("How did you travel?", "Bus").press("Next")
        self.assertTrue(visitor.find("Best moment?"), said)
        visitor.press("Next").press("Send")
        self.assertEqual([(row["travel"], row["fee"]) for row in self.rows()], [("Bus", "")], said)

    def test_condition_on_a_number(self):
        said = 'goal: "asks the question only if the answer ... is one of these"'
        self.use(form([ask("people", "How many people?", "number", min=0, max=60)],
                      [ask("alone", "Did you mind being alone?", show_if={"question": "people", "is": ["0", "1"]})],
                      [ask("best", "Best moment?")]))
        for typed, asked in (("0", True), ("1", True), ("10", False), ("", False)):
            visitor = self.visitor().fill("How many people?", typed).press("Next")
            self.assertEqual(bool(visitor.find("Did you mind being alone?")), asked, f"{said} typed {typed!r}")

    def test_condition_compares_whole_options(self):
        said = 'goal: "For tick boxes one match is enough."'
        options = ["Bus", "Bus tour; guided", "Boat, \"Heron\" & <co>"]
        self.use(form([ask("did", "What did you do?", "many", options=options)],
                      [ask("tour", "How was the tour?", show_if={"question": "did", "is": ["Bus tour; guided"]}),
                       ask("bus", "Was the bus late?", show_if={"question": "did", "is": ["Bus"]}),
                       ask("boat", "How was the boat?", show_if={"question": "did", "is": [options[2], "Bus"]})]))
        for ticked, wanted in ((["guided"], ["tour"]), (["Boat"], ["boat"]), (["guided", "Boat"], ["tour", "boat"])):
            visitor = self.visitor().fill("What did you do?", *ticked).press("Next")
            found = [name for name, text in (("tour", "How was the tour?"), ("bus", "Was the bus late?"), ("boat", "How was the boat?")) if visitor.find(text)]
            self.assertEqual(found, wanted, f"{said} ticked {ticked}")

    def test_sections_that_never_ask_anything(self):
        said = 'goal: "A section with nothing left to ask is skipped." and "No \"Back\" on the first page."'
        self.use(form([], [ask("one", "First?")], [], [ask("two", "Second?")], []))
        visitor = self.visitor()
        self.assertTrue(visitor.find("First?"), said)
        self.assertFalse([name for name in visitor.names() if "Back" in name], said)
        self.assertTrue(visitor.press("Next").find("Second?"), said)
        self.assertTrue(visitor.press("Next").shows("Check your answers"), said)
        self.assertTrue(visitor.press("Back").find("Second?"), said)
        visitor.press("Back")
        self.assertFalse([name for name in visitor.names() if "Back" in name], said)

    def test_text_of_several_lines_is_not_changed_on_the_way(self):
        said = 'README: "`long` ... Stored as the text" and goal: "keeps what was filled in on that page"'
        typed = "Otters!\r\n\r\n\"Two\" of them & a <heron>\r\n  by the pond"
        self.use(form([ask("best", "Best moment?", "long")], [ask("b", "Second?")], [ask("c", "Third?")]))
        visitor = self.visitor().fill("Best moment?", typed)
        for words in ("Next", "Next", "Back", "Back"):
            visitor.press(words)
        self.assertEqual(visitor.value("Best moment?").splitlines(), typed.splitlines(), said)
        visitor.press("Next").press("Next").press("Next").press("Send")
        with open(self.answers_path, encoding="utf-8", newline="") as file:
            self.assertEqual(next(base.csv.DictReader(file))["best"].splitlines(), typed.splitlines(), said)

    def test_broken_conditions_are_form_errors(self):
        said = 'goal: "`show_if` must refer to a question in an earlier section; anything else is a `FormError` when the form is loaded."'
        for rule in ("travel", {}, {"is": ["x"]}, {"question": None, "is": ["x"]}, {"question": ["one"], "is": ["x"]}, {"question": "two", "is": ["x"]},
                     {"question": "One?", "is": ["x"]}):
            self.form_path.write_text(json.dumps(form([ask("one", "One?")], [ask("two", "Two?", show_if=rule)])))
            with self.assertRaises(base.FormError, msg=f"{said} {rule}"):
                base.load_form(self.form_path)
