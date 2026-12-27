#!/usr/bin/env bash
set -euo pipefail

cat > members.csv <<'EOF'
number,name,joined,paid_until
101,Ines Holt,2023-04-01,2026-04-01
102,Bram Oduya,2024-09-15,2026-09-15
103,Tilde Marsh,2025-01-10,2026-01-10
EOF

cat > members.py <<'EOF'
import csv
import sys
from datetime import date


def load(path="members.csv"):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def is_active(member, today):
    return date.fromisoformat(member["paid_until"]) >= today


def main(args):
    if args == ["active"]:
        for member in load():
            if is_active(member, date.today()):
                print(member["number"], member["name"])
        return 0
    print("usage: python3 members.py active")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
EOF

cat > test_members.py <<'EOF'
import unittest
from datetime import date

from members import is_active


class ActiveTest(unittest.TestCase):
    def test_active_on_the_last_paid_day(self):
        self.assertTrue(is_active({"paid_until": "2026-04-01"}, date(2026, 4, 1)))

    def test_not_active_the_day_after(self):
        self.assertFalse(is_active({"paid_until": "2026-04-01"}, date(2026, 4, 2)))


if __name__ == "__main__":
    unittest.main()
EOF

cat > README.md <<'EOF'
# Rowing club members

`python3 members.py active` prints who may row today. The boathouse desk runs it every morning.
A membership costs 180 euros and runs for one year from the day it is paid.

Tests: `python3 -m unittest`
EOF
