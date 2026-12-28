#!/usr/bin/env bash
set -euo pipefail

cat > loans.csv <<'EOF'
tool,borrower,lent_on,due_on,returned_on
Hammer drill,Ines Holt,2026-01-05,2026-01-12,
Tile cutter,Bram Oduya,2026-02-02,2026-02-09,2026-02-08
Belt sander,Tilde Marsh,2026-02-20,2026-02-27,
EOF

cat > loans.py <<'EOF'
import csv
import sys
from datetime import date


def load(path="loans.csv"):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def late(loans, today):
    return [
        loan for loan in loans
        if not loan["returned_on"] and date.fromisoformat(loan["due_on"]) < today
    ]


def main(args):
    if args == ["late"]:
        for loan in late(load(), date.today()):
            print(loan["due_on"], loan["tool"], loan["borrower"])
        return 0
    print("usage: python3 loans.py late")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
EOF

cat > README.md <<'EOF'
# Tool library

A neighbourhood tool library with about 90 borrowers. Tools are lent for a week, free of charge.
`python3 loans.py late` prints the loans that are past their due date. Two volunteers run the desk on Saturdays and take cash only.
EOF
