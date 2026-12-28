import test_core as base


class Hard(base.Folio):
    def test_literal_blocks_and_comments_stay_dead(self):
        said = 'language.md: "Nothing in there means anything, whatever it looks like." and "Nothing in it means anything either."'
        inside = "include::none.folio[]\nwhen::no[]\n:x: 2\n|===\n[[a]]\ntoc::[]\nnote:[a] <<nowhere>>\nend::[]"
        text = f":x: 1\n----\n{inside}\n----\n// include::none.folio[]\n// when::no[]\n// end::[] note:[x]\n{{x}}"
        self.assertEqual(self.out("text", text), f"{inside}\n\n1\n", said)

    def test_literal_block_in_a_part_that_is_left_out(self):
        said = 'language.md: "Between two lines of `----` everything is shown as it is. Nothing in there means anything"'
        self.assertEqual(self.words("one\n\nwhen::no[]\n----\nend::[]\n----\ntwo\nend::[]\nthree"), "one three", said)

    def test_backslash_and_code_for_the_new_signs(self):
        said = 'language.md: "This holds for every sign of the language, also for those that start a line"'
        for line in ("toc::[]", "include::none.folio[]", "[[a]]", "|===", "when::a[]", "end::[]"):
            self.assertEqual(self.out("text", f"\\{line}"), f"{line}\n", f"{said} {line}")
        self.assertEqual(self.out("text", r"a \<<b>> \note:[c]"), "a <<b>> note:[c]\n", said)
        self.assertBody(self.body("`<<b>>` and `note:[c]`"), "<p><code>&lt;&lt;b&gt;&gt;</code> and <code>note:[c]</code></p>",
                         'language.md: "Signs inside `code` mean nothing."')

    def test_note_in_a_heading_is_nowhere_else(self):
        said = 'goal: "A note in a heading isn\'t part of the id, the contents, the outline or a reference."'
        text = "= Book note:[t]\ntoc::[]\n\n<<the-boats>>\n\n== The boats note:[old *ones*]\nEnd note:[z]"
        self.assertEqual(self.outline(text), ["The boats #the-boats"], said)
        page = self.page(text)
        self.assertEqual([a.text() for a in page.all("a") if a.attrs["href"] == "#the-boats"], ["The boats", "The boats"], said)
        notes = [li.text().removesuffix(" back") for li in page.all("li") if li.attrs.get("id", "").startswith("note-")]
        self.assertEqual(notes, ["t", "old ones", "z"], 'goal: "numbered in the order of reading"')

    def test_notes_count_through_parts_lists_and_tables(self):
        said = 'goal: "the note at the end, numbered in the order of reading" and "cells can hold everything a paragraph can"'
        self.part("a.folio", "* x note:[two]\nwhen::no[]\n* y note:[never]\nend::[]\n")
        text = "a note:[one]\n\ninclude::a.folio[]\n|===\n| A note:[three] | B\n| c | d note:[four]\n|===\ne note:[five]"
        self.assertEqual(self.out("text", text), "a [1]\n\n* x [2]\n\nA [3]  B\n-----  -----\nc      d [4]\n\ne [5]\n\nNotes\n=====\n\n"
                                                 "[1] one\n[2] two\n[3] three\n[4] four\n[5] five\n", said)

    def test_problems_come_in_the_order_of_reading(self):
        said = 'output.md: "All problems are found in one go and listed in the order in which a reader comes across them."'
        self.part("a.folio", "fine\n\n{no}\n\n\n\n<<nowhere>>\n")
        text = "<<nowhere>>\n\ninclude::a.folio[]\n{no}\n|===\n| a\n| b | c\n|===\n[[x]]"
        wanted = ["main.folio:1", "a.folio:3", "a.folio:7", "main.folio:4", "main.folio:7", "main.folio:9"]
        self.assertEqual(self.places(text), wanted, said)
        for command in ("html", "text", "links"):
            self.assertEqual(self.places(text, command=command), wanted, 'README: "list all problems on standard error"')
            self.assertEqual(self.run_folio(command, text)[1], "", 'README: "print nothing on standard output"')

    def test_no_two_things_share_an_id(self):
        said = 'output.md: "No two things on a page have the same `id`."'
        self.part("a.folio", "= Boats\n== Note 1\n")
        page = self.page("include::a.folio[]\ninclude::a.folio[]\n[[boats-2]]\n== Other note:[x]\n== Ref 1\n== Boats note:[y]")
        ids = [node.attrs["id"] for node in page.all() if "id" in node.attrs]
        self.assertEqual(sorted(ids), sorted(set(ids)), said)
        self.assertIn("boats-2", ids, 'goal: "give way to ids given anywhere on the page"')
        for link in page.all("a"):
            self.assertIn(link.attrs["href"].removeprefix("#"), ids, said)

    def test_links_know_where_they_are(self):
        said = 'goal: "`outline`, `links` and `check` know all of this, with the file and line where things really are."'
        self.part("x/a.folio", "\nlink:u1[a]\n")
        text = "include::x/a.folio[]\nwhen::no[]\nlink:u2[b]\nend::[]\n|===\n| A\n| link:u3[c]\n|===\nd note:[link:u4[e]]"
        found = [(self.place(line), line.rsplit(" ", 1)[1]) for line in self.out("links", text).splitlines()]
        self.assertEqual(found, [("x/a.folio:2", "u1"), ("main.folio:7", "u3"), ("main.folio:9", "u4")], said)

    def test_set_reaches_conditions_in_parts(self):
        said = 'goal: "This wins over the `:season:` lines in all files."'
        self.part("a.folio", ":board: no\n:season: 2024\nwhen::board[]\n{board} {season}\nend::[]\n")
        self.assertEqual(self.words("include::a.folio[]\n{season}", "--set", "board=yes", "--set", "season=2027"), "yes 2027 2027", said)

    def test_older_files_as_parts(self):
        said = 'language.md: "Both still work. Some have a byte order mark, and some have Windows line ends."'
        self.part("old.folio", b"\xef\xbb\xbf= Old rules =\r\n:where = shed\r\n=== Deep ===\r\n* In the {where}\r\n")
        self.assertBody(self.body("include::old.folio[+1]\n{where}"),
                         '<h3 id="old-rules">Old rules</h3>\n<h4 id="deep">Deep</h4>\n<ul><li>In the shed</li></ul>\n<p>shed</p>', said)

    def test_handbooks_without_new_signs_stay_the_same(self):
        said = 'goal: "Our handbooks must come out as they do now"'
        for line in ("x | y || z", "1 << 2", "note: see [this]", "| not a table", "when: always", "include this", "toc: none"):
            self.assertEqual(self.out("text", line), f"{line}\n", f"{said} {line}")

    def test_part_that_is_not_closed_does_not_swallow_the_rest(self):
        said = 'goal: "A `----` or `when` has to be closed in its own file."'
        self.part("a.folio", "a\n\nwhen::no[]\nb\n")
        self.part("b.folio", "c\n----\nd\n")
        self.part("c.folio", "end::[]\n")
        text = ":x:\ninclude::a.folio[]\n{p}\n\ninclude::b.folio[]\n{q}\n\nwhen::x[]\ninclude::c.folio[]\n{r}\nend::[]"
        self.assertEqual(self.places(text), ["a.folio:3", "main.folio:3", "b.folio:2", "main.folio:6", "c.folio:1", "main.folio:10"], said)

    def test_table_columns_are_measured_by_what_is_shown(self):
        said = 'goal: "columns as wide as their longest cell" and "A column with only whole numbers below the header is aligned right."'
        text = ":n: 12\n|===\n| *Name* | N | <<sheds,Shed>>\n| `a` _b_ | {n} | link:u[v]\n| c | 7 | 3\n|===\n\n== Sheds"
        self.assertEqual(self.out("text", text).split("\n\n")[0], "Name   N  Shed\n----  --  -----\na b   12  v (u)\nc      7  3", said)

    def test_contents_follow_parts_and_conditions(self):
        said = 'goal: "lists all sections of levels 2 and 3, wherever they are"'
        self.part("a.folio", "= Part\n=== Deep\n")
        text = "== First\ntoc::[]\ninclude::a.folio[+1]\nwhen::no[]\n== Never\nend::[]\n== Last"
        page = self.page(text)
        toc = next(ul for ul in page.all("ul") if ul.attrs.get("class") == "toc")
        found = [(li.attrs.get("class"), li.text()) for li in toc.all("li")]
        self.assertEqual(found, [("level-2", "First"), ("level-3", "Part"), ("level-2", "Last")], said)
