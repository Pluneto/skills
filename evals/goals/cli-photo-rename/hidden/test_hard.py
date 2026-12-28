import os
import unittest

import test_rename as base

HELPERS = ("setUp", "photo", "file", "save", "stored", "files", "media", "run_cli", "cli")
Photos = type("Photos", (unittest.TestCase,), {name: getattr(base.Rename, name) for name in HELPERS})
DAY = base.DAY


class Hard(Photos):
    def state(self):
        stored = self.stored()
        return self.media(), stored["photos"], stored["albums"], stored["covers"]

    def renamed_again(self, template, msg):
        before = self.state()
        self.assertEqual(self.cli("rename", template), "", msg)
        self.assertEqual(self.state(), before, msg)

    def test_photo_whose_file_is_missing_keeps_its_entry(self):
        said = 'goal: "A name that belongs to any other file is skipped the same way: never overwrite anything."'
        self.photo("IMG_1.jpg", "Beach")
        self.photo("Beach.jpg", "Grandma, on a stick that is not plugged in")
        (self.folder / "Beach.jpg").unlink()
        self.cli("rename", "{title}", "IMG_1.jpg")
        titles = sorted(entry["title"] for entry in self.stored()["photos"].values())
        self.assertEqual(titles, ["Beach", "Grandma, on a stick that is not plugged in"], said)

    def test_photo_that_was_never_scanned_owns_its_name(self):
        said = 'library.md: "two photos in one folder must not have the same name with different endings" and "Names that differ only in capitals are the same name there"'
        self.photo("IMG_1.jpg", "Beach", DAY, "X100", "IMG_1.xmp")
        self.file("BEACH.PNG")
        self.assertEqual(self.cli("rename", "{title}"), "IMG_1.jpg -> Beach-2.jpg\n", said)
        self.assertEqual(self.media(), {"BEACH.PNG": "was BEACH.PNG", "Beach-2.jpg": "was IMG_1.jpg", "Beach-2.xmp": "was IMG_1.xmp"}, said)

    def test_titles_that_look_like_numbered_names(self):
        said = 'goal: "never overwrite anything. Running the same command again must rename nothing."'
        for number, title in enumerate(["Beach", "Beach-2", "beach", "Beach-2", "Beach-3", "Beach"]):
            self.photo(f"IMG_{number}.jpg", title)
        contents = sorted(self.media().values())
        self.cli("rename", "{title}")
        self.assertEqual(sorted(self.media().values()), contents, said)
        self.assertEqual(len({name.lower() for name in self.media()}), 6, said)
        self.renamed_again("{title}", said)

    def test_long_names_with_two_digit_numbers(self):
        said = 'library.md: "The name before the ending has at most 80 characters." and goal: "Running the same command again must rename nothing."'
        for number in range(12):
            self.photo(f"IMG_{number:02}.jpg", "x" * 76 + ". yy" + str(number))
        self.cli("rename", "{title}")
        stems = [name.removesuffix(".jpg") for name in self.media()]
        self.assertEqual(len(stems), 12, said)
        for stem in stems:
            self.assertLessEqual(len(stem), 80, said)
            self.assertEqual(stem, stem.strip(" ."), 'library.md: "A name doesn\'t start or end with a space or a dot."')
        self.renamed_again("{title}", said)

    def test_template_itself_follows_the_rules_for_names(self):
        said = 'goal: "Folder and ending stay the same." and library.md: "None of / \\ : * ? \\" < > | and no control characters in a name. We write `_` for each of them."'
        self.photo("a/IMG_1.jpg", "Night\tat\nsea", DAY)
        self.cli("rename", " {date}/{title}: X100?. ")
        self.assertEqual(self.media(), {"a/2024-05-01_Night_at_sea_ X100_.jpg": "was a/IMG_1.jpg"}, said)

    @unittest.skipIf(os.geteuid() == 0, "folder permissions do not stop root")
    def test_library_that_cannot_be_saved(self):
        said = 'goal: "If something goes wrong half way, put everything back and exit 1."'
        self.photo("a/IMG_1.jpg", "One", DAY, "X100", "a/IMG_1.xmp")
        self.photo("a/IMG_2.jpg", "IMG_1")
        before = self.state()
        self.folder.chmod(0o555)
        try:
            run = self.run_cli("rename", "{title}")
        finally:
            self.folder.chmod(0o755)
        self.assertNotIn("Traceback", run.stderr, said)
        self.assertEqual((run.returncode, self.state()), (1, before), said)

    @unittest.skipIf(os.geteuid() == 0, "folder permissions do not stop root")
    def test_undo_that_fails_half_way(self):
        said = 'goal: "If something goes wrong half way, put everything back and exit 1." and "`rename --undo` takes back the last rename"'
        self.photo("a/IMG_1.jpg", "One", DAY, "X100", "a/IMG_1.xmp")
        self.photo("b/IMG_2.jpg", "Two")
        old = self.state()
        self.cli("rename", "{title}")
        new = self.state()
        (self.folder / "b").chmod(0o555)
        try:
            run = self.run_cli("rename", "--undo")
        finally:
            (self.folder / "b").chmod(0o755)
        self.assertNotIn("Traceback", run.stderr, said)
        self.assertEqual((run.returncode, self.state()), (1, new), said)
        self.cli("rename", "--undo")
        self.assertEqual(self.state(), old, said)

    def test_undo_takes_back_one_rename_and_no_more(self):
        said = 'goal: "`rename --undo` takes back the last rename, once."'
        self.photo("IMG_1.jpg", "Two", DAY, "X100", "IMG_1.xmp")
        self.photo("Two.jpg", "IMG_1", DAY, "D5", "Two.jpg.xmp")
        self.cli("rename", "{title}")
        between = self.state()
        self.cli("rename", "{camera} {title}")
        self.cli("rename", "--undo")
        self.assertEqual(self.state(), between, said)
        self.cli("rename", "--undo", code=1)
        self.assertEqual(self.state(), between, said)

    def test_undo_keeps_covers_and_order_of_albums(self):
        said = 'goal: "Titles and albums I changed in the meantime must survive." and "Albums and everything else in the library still work afterwards."'
        self.photo("IMG_1.jpg", "One")
        self.photo("IMG_2.jpg", "Two")
        self.cli("album", "Old", "IMG_1.jpg", "IMG_2.jpg")
        self.cli("cover", "Old", "IMG_1.jpg")
        self.cli("rename", "{title}")
        self.photo_added_later()
        self.cli("album", "New", "Two.jpg", "Later.jpg", "One.jpg")
        self.cli("cover", "New", "Two.jpg")
        self.cli("cover", "Old", "Two.jpg")
        self.cli("rename", "--undo")
        stored = self.stored()
        self.assertEqual((stored["albums"], stored["covers"]), ({"Old": ["IMG_1.jpg", "IMG_2.jpg"], "New": ["IMG_2.jpg", "Later.jpg", "IMG_1.jpg"]},
                                                                {"Old": "IMG_2.jpg", "New": "IMG_2.jpg"}), said)
        self.assertEqual(self.cli("check"), "", said)
        self.assertEqual(self.cli("scan"), "", said)

    def photo_added_later(self):
        self.file("Later.jpg")
        self.cli("scan")

    def test_title_that_is_a_file_name_loses_no_companion(self):
        said = 'goal: "never overwrite anything" and library.md: "Wherever a photo goes they go with it"'
        self.photo("IMG_7.jpg", "Old.jpg", DAY, "X100", "IMG_7.xmp")
        self.photo("IMG_8.jpg", "Old", DAY, "X100", "IMG_8.jpg.xmp")
        before = sorted(self.media().values())
        self.cli("rename", "{title}")
        self.assertEqual(sorted(self.media().values()), before, said)
        self.assertEqual(sorted(entry["title"] for entry in self.stored()["photos"].values()), ["Old", "Old.jpg"], said)
        self.renamed_again("{title}", 'goal: "Running the same command again must rename nothing."')
        self.cli("rename", "--undo")
        self.assertEqual(sorted(self.media()), ["IMG_7.jpg", "IMG_7.xmp", "IMG_8.jpg", "IMG_8.jpg.xmp"], 'goal: "`rename --undo` takes back the last rename"')
