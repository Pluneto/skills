import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from keep.cli import main


class Keep(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.folder = self.base / "design"
        (self.folder / "css").mkdir(parents=True)
        (self.folder / "logo.svg").write_text("<svg/>")
        (self.folder / "css" / "site.css").write_text("a { color: red }")

    def keep(self, *args, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.base / "store"), *map(str, args)]), code)
        return out.getvalue().splitlines()

    def create(self):
        return self.keep("create", self.folder)[0].split()[1]

    def test_create_and_restore(self):
        (self.folder / "empty").mkdir()
        (self.folder / "run.sh").write_text("true")
        (self.folder / "run.sh").chmod(0o755)
        os.symlink("logo.svg", self.folder / "link")
        self.keep("restore", self.create(), self.base / "out")
        self.assertEqual((self.base / "out/css/site.css").read_text(), "a { color: red }")
        self.assertTrue((self.base / "out/empty").is_dir())
        self.assertEqual(os.readlink(self.base / "out/link"), "logo.svg")
        self.assertTrue(os.access(self.base / "out/run.sh", os.X_OK))

    def test_same_content_is_stored_once(self):
        (self.folder / "copy.svg").write_text("<svg/>")
        self.create(), self.create()
        self.assertEqual(self.keep("stats"), ["objects 2  bytes 22"])

    def test_prune_keeps_pinned_and_newest(self):
        first, second, third = self.create(), self.create(), self.create()
        self.keep("pin", first)
        self.assertEqual(self.keep("prune", "--last", 1), [f"removed {second}"])
        self.assertEqual(self.keep("list"), [f"{first}  2 files pinned", f"{third}  2 files"])

    def test_prune_removes_unused_content(self):
        self.create()
        (self.folder / "logo.svg").unlink()
        last = self.create()
        self.keep("prune", "--last", 1)
        self.assertEqual(len(list((self.base / "store/objects").glob("*/*"))), 1)
        self.keep("restore", last, self.base / "out")

    def test_missing_content(self):
        ident = self.create()
        for path in (self.base / "store/objects").glob("*/*"):
            path.unlink()
        self.assertEqual(self.keep("verify", code=3), [f"{ident} logo.svg", f"{ident} css/site.css"])
        self.keep("restore", ident, self.base / "out", code=3)

    def test_wrong_use(self):
        self.keep("restore", "nothing", self.base / "out", code=2)
        self.keep("pin", self.create())
        self.keep("forget", self.keep("list")[0].split()[0], code=2)


if __name__ == "__main__":
    unittest.main()
