import test_set_include as base


class Hard(base.Conf):
    def test_comments_behind_every_line_of_a_value_stay(self):
        said = 'goal: "Nothing else in the file changes, not even the spacing or the comment behind the value."'
        text = "[a]\nwater = 06:00,   # before the sun\n        # not at noon!\n        18:00   # after work\nfan = no\n"
        path = self.file("a.conf", text)
        self.conf("set", path, "a.water", "07:00")
        self.assertEqual(self.listed(path), ["a.water = 07:00", "a.fan = no"], 'goal: "Afterwards `get` prints exactly that value."')
        for comment in ("# before the sun", "# not at noon!", "# after work"):
            self.assertIn(comment, self.text(path), said)

    def test_unset_keeps_a_comment_line_inside_a_value(self):
        said = 'goal: "`unset FILE KEY` removes a setting ... Comment lines stay."'
        path = self.file("a.conf", "[a]\nwater = 06:00,\n        # not at noon!\n        18:00\nfan = no\n")
        self.conf("unset", path, "a.water")
        self.assertEqual(self.text(path), "[a]\n        # not at noon!\nfan = no\n", said)
        self.assertEqual(self.listed(path), ["a.fan = no"], said)

    def test_limits_reach_across_files(self):
        said = 'goal: "`set` refuses a value that `check` would complain about, with exit code 1."'
        self.file("shared/warm.conf", "[a]\ntemp_min = 10\n[b]\ntemp_max = 20\n")
        path = self.file("a.conf", "include shared/warm.conf\n[a]\nfan = no\n[b]\nfan = no\n")
        before = self.text(path)
        for key, value in (("a.temp_max", "9"), ("b.temp_min", "21")):
            self.conf("set", path, key, value, code=1)
            self.assertEqual(self.text(path), before, said)
        self.conf("set", path, "a.temp_max", "11")
        self.assertEqual(self.conf("check", path), "", said)

    def test_values_that_look_like_something_else(self):
        said = 'goal: "Afterwards `get` prints exactly that value."'
        for value in ("-x", "[north]", "include a.conf", "; x", "# x", "C:\\", '"quoted"', "\ttab", "a = b", "1,\n  2", "\\n"):
            for text in ("[s]\nk = 1 # c\n", '[s]\nk: "old"   # c\n', "[s]\nk = 1,\n  2\n", "[s]\n"):
                path = self.file("a.conf", text)
                self.conf("set", path, "s.k", value)
                self.assertEqual(self.get(path, "s.k"), value, f"{said} {text!r}")

    def test_file_without_a_last_line_end(self):
        said = 'goal: "only its value changes ... Nothing else in the file changes"'
        for text, new in (("a = 1\nk = 2", "a = 1\nk = 3"), ("a = 1\r\nk = 2 # c", "a = 1\r\nk = 3 # c"), ('k = "2"', 'k = "3"')):
            path = self.file("a.conf", text)
            self.conf("set", path, "k", "3")
            self.assertIn(self.text(path).replace('"', ""), (new.replace('"', ""),), said)

    def test_line_that_goes_on_is_no_include(self):
        said = 'format.md: "A line that starts with a space or tab goes on with the value of the line above, with one space in between."'
        path = self.file("a.conf", "note = in the\n  include none.conf\n\tfile\nlast = 1\n")
        self.assertEqual(self.get(path, "note"), "in the include none.conf file", said)
        self.conf("set", path, "last", "2")
        self.assertEqual(self.text(path), "note = in the\n  include none.conf\n\tfile\nlast = 2\n", said)

    def test_setting_that_wins_over_an_include_is_changed_in_place(self):
        said = 'goal: "If FILE has the setting, only its value changes."'
        self.file("shared/north.conf", "[north]\ntemp_min = 5\n")
        path = self.file("a.conf", "[north]\nfan = no\ninclude shared/north.conf\n[south]\nfan = no\n")
        self.conf("set", path, "north.temp_min", "9")
        first = self.text(path)
        self.assertEqual(first.count("9"), 1, 'goal: "A new one goes to the end of its section"')
        self.conf("set", path, "north.temp_min", "8")
        self.assertEqual(self.text(path), first.replace("9", "8"), said)
        self.conf("unset", path, "north.temp_min", code=1)
        self.assertEqual(self.text(path), first.replace("9", "8"), 'goal: "refuse, name that file, and leave FILE as it is"')

    def test_setting_outside_the_sections_wins_over_an_include(self):
        said = 'goal: "`set FILE KEY VALUE` changes a setting. Afterwards `get` prints exactly that value."'
        self.file("shared/name.conf", "name = Shared\nplace = yard\n")
        for text in ("name = Mine\ninclude shared/name.conf\n[a]\nk = 1\n", "include shared/name.conf\n[a]\nk = 1\n", "include shared/name.conf"):
            path = self.file("a.conf", text)
            self.conf("set", path, "name", "New")
            self.assertEqual((self.get(path, "name"), self.get(path, "place")), ("New", "yard"), f"{said} {text!r}")

    def test_file_deep_down_is_the_one_that_is_named(self):
        said = 'goal: "If a setting also comes from an included file ... name that file" and "`check` names the right file too"'
        self.file("one/two/three.conf", "\n[north]\nlight = 200\n")
        self.file("one/two.conf", "include two/three.conf\n[north]\nfan = no\n")
        path = self.file("a.conf", "[north]\ninclude one/two.conf\nlight = 300\n")
        self.conf("unset", path, "north.light", code=1)
        self.assertIn("three.conf", self.err, said)
        self.file("a.conf", "[north]\ninclude one/two.conf\n")
        [line] = self.conf("check", path, code=1).splitlines()
        self.assertTrue(line.split(": ")[0].endswith("two/three.conf:3"), f"{said} {line}")
        [light] = [line for line in self.conf("list", path, "--origin").splitlines() if "north.light" in line]
        self.assertTrue(light.endswith("two/three.conf:3: north.light = 200"), f"{said} {light}")

    def test_same_file_twice_is_no_circle(self):
        said = 'goal: "Included files can include others. A missing file or a circle is a problem" and "As always, the last one counts"'
        self.file("base.conf", "light = 1\nfan = no\n")
        self.file("east.conf", "include base.conf\nlight = 2\n")
        self.file("west.conf", "include base.conf\n[west]\nfan = yes\n")
        path = self.file("a.conf", "include east.conf\ninclude west.conf\n[x]\ninclude base.conf\n")
        self.assertEqual(sorted(self.listed(path)), ["fan = no", "light = 1", "west.fan = yes"], said)
