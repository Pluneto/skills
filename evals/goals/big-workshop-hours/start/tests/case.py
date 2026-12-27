import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ShopCase(unittest.TestCase):
    today = "2026-04-10"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "shop"
        self.folder.mkdir()

    def write(self, name, content):
        path = self.folder / name
        if name.endswith(".jsonl"):
            content = "".join(json.dumps(line) + "\n" for line in content)
        elif not isinstance(content, str):
            content = json.dumps(content)
        path.write_text(content, encoding="utf-8")
        return path

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "shoptime", *map(str, args)], cwd=ROOT, capture_output=True, text=True,
                             encoding="utf-8", env={**os.environ, "SHOPTIME": str(self.folder), "SHOPTIME_TODAY": self.today,
                                                    "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.err = run.stderr
        return run.stdout
