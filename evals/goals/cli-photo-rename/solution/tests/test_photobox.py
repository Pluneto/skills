import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PhotoCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def files(self, *names):
        for name in names:
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)

    def data(self):
        return json.loads((self.folder / "photobox.json").read_text())

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "photobox", *args], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "PHOTOBOX": str(self.folder)})
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout


class Photobox(PhotoCase):
    def setUp(self):
        super().setUp()
        self.files("2024/IMG_1.jpg", "2024/IMG_1.xmp", "2024/IMG_1.jpg.xmp", "2024/IMG_10.xmp", "2024/IMG_2.PNG", "notes.txt")
        self.cli("scan")

    def test_scan_and_list(self):
        self.cli("set", "2024/IMG_1.jpg", "--title", "Beach", "--taken", "2024-05-01T14:22:33")
        self.assertEqual(self.cli("list"), "2024/IMG_1.jpg  2024-05-01 14:22  Beach\n2024/IMG_2.PNG  unknown\n")
        self.assertEqual(self.cli("scan"), "")

    def test_old_time_format(self):
        data = self.data()
        data["photos"]["2024/IMG_2.PNG"]["taken"] = "2022:05:01 10:00:00"
        (self.folder / "photobox.json").write_text(json.dumps(data))
        self.assertIn("2022-05-01 10:00", self.cli("list"))

    def test_albums(self):
        self.cli("album", "Summer", "2024/IMG_2.PNG", "2024/IMG_1.jpg")
        self.cli("cover", "Summer", "2024/IMG_1.jpg")
        self.assertEqual(self.cli("list", "--album", "Summer").splitlines()[0], "2024/IMG_2.PNG  unknown")
        self.assertEqual(self.cli("check"), "")
        self.cli("album", "Summer", "nope.jpg", code=1)

    def test_remove_takes_companions(self):
        self.cli("remove", "2024/IMG_1.jpg")
        self.assertEqual(sorted(p.name for p in (self.folder / "2024").iterdir()), ["IMG_10.xmp", "IMG_2.PNG"])

    def test_check_finds_missing_files(self):
        (self.folder / "2024/IMG_2.PNG").unlink()
        self.assertEqual(self.cli("check", code=1), "missing file: 2024/IMG_2.PNG\n")

    def test_wrong_time(self):
        self.cli("set", "2024/IMG_1.jpg", "--taken", "yesterday", code=1)


class Rename(PhotoCase):
    def setUp(self):
        super().setUp()
        self.files("a/1.jpg", "a/1.jpg.xmp", "a/2.png", "a/3.JPG", "a/3.wav")
        self.cli("scan")
        for name, hour, title in (("a/1.jpg", 12, "Sea"), ("a/2.png", 11, "SEA"), ("a/3.JPG", 10, "a: b?")):
            self.cli("set", name, "--title", title, "--taken", f"2024-05-01T{hour}:00:00")
        self.cli("album", "All", "a/1.jpg", "a/2.png")
        self.cli("cover", "All", "a/2.png")

    def names(self):
        return {p.name: p.read_text() for p in (self.folder / "a").iterdir()}

    def test_rename_and_undo(self):
        before, data = self.names(), self.data()
        lines = "a/1.jpg -> a/Sea-2.jpg\na/2.png -> a/SEA.png\na/3.JPG -> a/a_ b_.JPG\n"
        self.assertEqual(self.cli("rename", "{title}", "--dry-run"), lines)
        self.assertEqual(self.names(), before)
        self.assertEqual(self.cli("rename", "{title}"), lines)
        self.assertEqual(self.names(), {"Sea-2.jpg": "a/1.jpg", "Sea-2.jpg.xmp": "a/1.jpg.xmp", "SEA.png": "a/2.png",
                                        "a_ b_.JPG": "a/3.JPG", "a_ b_.wav": "a/3.wav"})
        self.assertEqual(self.data()["albums"], {"All": ["a/Sea-2.jpg", "a/SEA.png"]})
        self.assertEqual(self.data()["covers"], {"All": "a/SEA.png"})
        self.assertEqual(self.cli("rename", "{title}"), "")
        self.cli("rename", "--undo")
        self.assertEqual((self.names(), self.data()["photos"]), (before, data["photos"]))
        self.cli("rename", "--undo", code=1)

    def test_swap(self):
        self.cli("set", "a/1.jpg", "--title", "3")
        self.cli("set", "a/3.JPG", "--title", "1")
        self.cli("rename", "{title}", "a/1.jpg", "a/3.JPG")
        self.assertEqual(self.names()["3.jpg"], "a/1.jpg")
        self.assertEqual(self.names()["1.JPG"], "a/3.JPG")
        self.assertEqual(self.names()["1.wav"], "a/3.wav")

    def test_refused(self):
        before = self.names()
        self.cli("rename", "{camera}", code=1)
        self.cli("rename", "{size}", code=2)
        self.cli("rename", code=2)
        self.files("a/Sea.xmp")
        self.cli("rename", "{title}", "a/1.jpg")
        self.assertIn("Sea-2.jpg", self.names())
        self.files("a/1.jpg")
        self.cli("rename", "--undo", code=1)
        self.assertEqual(len(self.names()), len(before) + 2)


if __name__ == "__main__":
    unittest.main()
