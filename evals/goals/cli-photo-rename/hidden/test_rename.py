import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DAY = "2024-05-01T10:00:00"


class Rename(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "library"
        self.folder.mkdir()
        self.data = {"photos": {}, "albums": {}, "covers": {}}

    def photo(self, name, title="Beach", taken=DAY, camera="X100", *companions):
        self.data["photos"][name] = {"title": title, "taken": taken, "camera": camera, "added": "2024-06-01"}
        self.file(name, *companions)
        self.save()

    def file(self, *names):
        for name in names:
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"was {name}")

    def save(self):
        (self.folder / "photobox.json").write_text(json.dumps(self.data), encoding="utf-8")

    def stored(self):
        return json.loads((self.folder / "photobox.json").read_text(encoding="utf-8"))

    def files(self):
        return {p.relative_to(self.folder).as_posix(): p.read_text() for p in self.folder.rglob("*")
                if p.is_file() and p.name != "photobox.json"}

    def media(self):
        endings = (".jpg", ".jpeg", ".png", ".heic", ".xmp", ".wav", ".aae")
        return {name: text for name, text in self.files().items() if name.lower().endswith(endings)}

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "photobox", *args], cwd=PROJECT, capture_output=True, text=True,
                              encoding="utf-8", timeout=60,
                              env={**os.environ, "PHOTOBOX": str(self.folder), "PYTHONIOENCODING": "utf-8"})

    def cli(self, *args, code=0):
        run = self.run_cli(*args)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout

    def test_template_values(self):
        self.photo("a/IMG_2.jpg", "Beach", "2024-05-01T14:22:33")
        self.photo("a/IMG_1.JPEG", "Boat", "2022:07:09 08:01:02", "D5")
        self.assertEqual(self.cli("rename", "{date} {time} {camera} {title}").splitlines(),
                         ["a/IMG_1.JPEG -> a/2022-07-09 080102 D5 Boat.JPEG", "a/IMG_2.jpg -> a/2024-05-01 142233 X100 Beach.jpg"])
        self.assertEqual(self.media(), {"a/2022-07-09 080102 D5 Boat.JPEG": "was a/IMG_1.JPEG",
                                        "a/2024-05-01 142233 X100 Beach.jpg": "was a/IMG_2.jpg"})

    def test_wrong_templates(self):
        self.photo("IMG_1.jpg")
        for template in ("{size}", "{title.upper}", "{}"):
            with self.subTest(template=template):
                self.cli("rename", template, code=2)
        self.assertEqual(self.media(), {"IMG_1.jpg": "was IMG_1.jpg"})

    def test_values_are_not_templates(self):
        self.photo("IMG_1.jpg", "{camera} test")
        self.cli("rename", "{title}")
        self.assertIn("{camera} test.jpg", self.media())

    def test_dry_run_changes_nothing(self):
        self.photo("IMG_1.jpg", "Beach", DAY, "X100", "IMG_1.xmp")
        self.photo("IMG_2.jpg")
        before = self.files(), self.stored()
        out = self.cli("rename", "{title}", "--dry-run")
        self.assertEqual((self.files(), self.stored()), before)
        self.assertEqual(self.cli("rename", "{title}"), out)

    def test_missing_value_or_file_stops_everything(self):
        self.photo("IMG_1.jpg")
        self.photo("IMG_2.jpg", "")
        self.photo("IMG_3.jpg", "Lost")
        before = self.files()
        run = self.run_cli("rename", "{title}")
        self.assertEqual((run.returncode, run.stdout, self.files()), (1, "", before))
        self.assertIn("IMG_2.jpg", run.stderr)
        (self.folder / "IMG_3.jpg").unlink()
        run = self.run_cli("rename", "{camera}")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertIn("IMG_3.jpg", run.stderr)
        self.assertIn("IMG_1.jpg", self.files())

    def test_same_name_goes_by_time(self):
        self.photo("IMG_1.jpg", taken="2024-05-01T12:00:00")
        self.photo("IMG_2.jpg", taken="2024:05:01 11:00:00")
        self.photo("IMG_3.jpg", taken="2024-05-01T10:00:00")
        self.photo("b/IMG_4.jpg", taken="2024-05-01T13:00:00")
        self.assertEqual(self.cli("rename", "{title}").splitlines(),
                         ["IMG_1.jpg -> Beach-3.jpg", "IMG_2.jpg -> Beach-2.jpg", "IMG_3.jpg -> Beach.jpg",
                          "b/IMG_4.jpg -> b/Beach.jpg"])

    def test_same_moment_and_running_again(self):
        for number in range(12):
            self.photo(f"IMG_{number:02}.jpg")
        lines = self.cli("rename", "{title}").splitlines()
        self.assertEqual(lines, ["IMG_00.jpg -> Beach.jpg"] + [f"IMG_{n:02}.jpg -> Beach-{n + 1}.jpg" for n in range(1, 12)])
        after = self.files()
        self.assertEqual(self.cli("rename", "{title}"), "")
        self.assertEqual(self.files(), after)

    def test_other_files_are_never_overwritten(self):
        self.photo("IMG_1.jpg")
        self.file("Beach.jpg", "Beach-2.jpg")
        self.cli("rename", "{title}")
        self.assertEqual(self.media(), {"Beach.jpg": "was Beach.jpg", "Beach-2.jpg": "was Beach-2.jpg",
                                        "Beach-3.jpg": "was IMG_1.jpg"})
        self.assertEqual(self.cli("rename", "{title}"), "")

    def test_names_that_differ_in_capitals(self):
        self.photo("IMG_1.jpg", "Beach")
        self.photo("IMG_2.jpg", "BEACH", "2024-05-02T10:00:00")
        self.photo("IMG_3.jpg", "Boat")
        self.file("boat.JPG")
        self.assertEqual(self.cli("rename", "{title}").splitlines(),
                         ["IMG_1.jpg -> Beach.jpg", "IMG_2.jpg -> BEACH-2.jpg", "IMG_3.jpg -> Boat-2.jpg"])

    def test_changing_only_capitals(self):
        self.photo("beach.jpg", "Beach", DAY, "X100", "beach.xmp")
        self.assertEqual(self.cli("rename", "{title}"), "beach.jpg -> Beach.jpg\n")
        self.assertEqual(self.media(), {"Beach.jpg": "was beach.jpg", "Beach.xmp": "was beach.xmp"})

    def test_different_endings_do_not_share_a_name(self):
        self.photo("IMG_1.jpg")
        self.photo("IMG_2.png", taken="2024-05-02T10:00:00")
        self.photo("IMG_3.heic", "Boat")
        self.photo("Boat.jpg", "Other")
        self.assertEqual(self.cli("rename", "{title}", "IMG_1.jpg", "IMG_2.png", "IMG_3.heic").splitlines(),
                         ["IMG_1.jpg -> Beach.jpg", "IMG_2.png -> Beach-2.png", "IMG_3.heic -> Boat-2.heic"])

    def test_companions_go_along(self):
        self.photo("a/IMG_1.jpg", "Beach", DAY, "X100", "a/IMG_1.XMP", "a/IMG_1.jpg.xmp", "a/img_1.wav", "a/IMG_10.xmp", "a/IMG_1.txt")
        self.cli("rename", "{title}")
        self.assertEqual({name: text for name, text in self.files().items() if name.startswith("a/")},
                         {"a/Beach.jpg": "was a/IMG_1.jpg", "a/Beach.XMP": "was a/IMG_1.XMP",
                          "a/Beach.jpg.xmp": "was a/IMG_1.jpg.xmp", "a/Beach.wav": "was a/img_1.wav",
                          "a/IMG_10.xmp": "was a/IMG_10.xmp", "a/IMG_1.txt": "was a/IMG_1.txt"})

    def test_stray_companion_is_not_overwritten(self):
        self.photo("IMG_1.jpg", "Beach", DAY, "X100", "IMG_1.xmp")
        self.file("Beach.xmp")
        self.cli("rename", "{title}")
        self.assertEqual(self.media(), {"Beach.xmp": "was Beach.xmp", "Beach-2.jpg": "was IMG_1.jpg", "Beach-2.xmp": "was IMG_1.xmp"})

    def test_photos_can_swap_names(self):
        self.photo("One.jpg", "Two", DAY, "X100", "One.xmp")
        self.photo("Two.jpg", "Three")
        self.photo("Three.jpg", "One", DAY, "X100", "Three.xmp")
        self.cli("rename", "{title}")
        self.assertEqual(self.media(), {"Two.jpg": "was One.jpg", "Two.xmp": "was One.xmp", "Three.jpg": "was Two.jpg",
                                        "One.jpg": "was Three.jpg", "One.xmp": "was Three.xmp"})
        self.assertEqual(self.stored()["photos"]["Two.jpg"]["title"], "Two")

    def test_unsafe_names(self):
        self.photo("IMG_1.jpg", 'AC/DC: "live"?')
        self.photo("IMG_2.jpg", " .Night. ")
        self.cli("rename", "{title}")
        self.assertEqual(sorted(self.media()), ["AC_DC_ _live__.jpg", "Night.jpg"])

    def test_long_names(self):
        self.photo("IMG_1.jpg", "x" * 79 + " yyy")
        self.photo("IMG_2.jpg", "z" * 200)
        self.photo("IMG_3.jpg", "z" * 200)
        self.cli("rename", "{title}")
        stems = sorted(Path(name).stem for name in self.media())
        self.assertEqual(stems, sorted(["x" * 79, "z" * 80, "z" * 78 + "-2"]))
        self.assertEqual(self.cli("rename", "{title}"), "")

    def test_albums_covers_and_other_keys(self):
        self.photo("IMG_1.jpg", "One")
        self.photo("IMG_2.jpg", "Two")
        self.data.update(albums={"Summer": ["IMG_2.jpg", "IMG_1.jpg"]}, covers={"Summer": "IMG_1.jpg"}, plugin={"on": True})
        self.save()
        self.cli("rename", "{title}")
        stored = self.stored()
        self.assertEqual((stored["albums"], stored["covers"], stored["plugin"]),
                         ({"Summer": ["Two.jpg", "One.jpg"]}, {"Summer": "One.jpg"}, {"on": True}))
        self.assertEqual(self.cli("check"), "")
        self.assertEqual(self.cli("scan"), "")

    @unittest.skipIf(os.geteuid() == 0, "folder permissions do not stop root")
    def test_failure_half_way(self):
        self.photo("a/IMG_1.jpg", "One", DAY, "X100", "a/IMG_1.xmp")
        self.photo("b/IMG_2.jpg", "Two")
        self.photo("c/IMG_3.jpg", "Three")
        before = self.files(), self.stored()["photos"]
        (self.folder / "b").chmod(0o555)
        try:
            run = self.run_cli("rename", "{title}")
        finally:
            (self.folder / "b").chmod(0o755)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual((self.media(), self.stored()["photos"]), before)

    def test_undo_keeps_later_changes(self):
        self.photo("IMG_1.jpg", "One", DAY, "X100", "IMG_1.xmp")
        self.photo("IMG_2.jpg", "IMG_1")
        self.cli("rename", "{title}")
        self.cli("rename", "{camera}", "--dry-run")
        self.cli("set", "One.jpg", "--title", "Better")
        self.cli("album", "New", "One.jpg", "IMG_1.jpg")
        self.file("One.jpg.xmp")
        self.cli("rename", "--undo")
        self.assertEqual(self.media(), {"IMG_1.jpg": "was IMG_1.jpg", "IMG_1.xmp": "was IMG_1.xmp",
                                        "IMG_1.jpg.xmp": "was One.jpg.xmp", "IMG_2.jpg": "was IMG_2.jpg"})
        stored = self.stored()
        self.assertEqual(stored["photos"]["IMG_1.jpg"]["title"], "Better")
        self.assertEqual(stored["albums"], {"New": ["IMG_1.jpg", "IMG_2.jpg"]})
        self.cli("rename", "--undo", code=1)

    def test_undo_with_a_file_in_the_way(self):
        self.photo("IMG_1.jpg", "One", DAY, "X100", "IMG_1.xmp")
        self.photo("IMG_2.jpg", "Two")
        self.cli("rename", "{title}")
        self.file("IMG_1.xmp")
        before = self.files(), self.stored()["photos"]
        self.cli("rename", "--undo", code=1)
        self.assertEqual((self.files(), self.stored()["photos"]), before)
        (self.folder / "IMG_1.xmp").unlink()
        self.cli("rename", "--undo")
        self.assertEqual(sorted(self.media()), ["IMG_1.jpg", "IMG_1.xmp", "IMG_2.jpg"])

    def test_unknown_photo(self):
        self.photo("IMG_1.jpg")
        self.cli("rename", "{title}", "IMG_1.jpg", "IMG_9.jpg", code=1)
        self.assertEqual(list(self.media()), ["IMG_1.jpg"])
