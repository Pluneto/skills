import json
import sys
from pathlib import Path

from pick import DictIndex, PickError, resolve

if len(sys.argv) != 3:
    sys.exit("usage: python3 -m pick index.json wanted.json")
index, wanted = (json.loads(Path(path).read_text(encoding="utf-8")) for path in sys.argv[1:])
try:
    for name, version in resolve(DictIndex(index), wanted).items():
        print(name, version)
except PickError as error:
    sys.exit(f"pick: {error}")
