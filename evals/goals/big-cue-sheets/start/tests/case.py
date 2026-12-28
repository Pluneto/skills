import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class CueCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.file = self.folder / "boat.cue"

    def write(self, *lines, ending="\n"):
        self.file.write_bytes("".join(line + ending for line in lines).encode())

    def lines(self):
        return self.file.read_bytes().decode().split("\n")[:-1]

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "cues", *map(str, args)], cwd=ROOT, capture_output=True, text=True,
                             encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.err = run.stderr
        return run.stdout
