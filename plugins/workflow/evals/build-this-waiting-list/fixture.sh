#!/usr/bin/env bash
set -euo pipefail

mkdir -p plans

cat > waiting.csv <<'EOF'
child,born,parent,days_wanted,updated_on
Juno Vale,2025-03-14,Mara Vale,3,2025-11-20
Otis Brandt,2025-01-02,Femke Brandt,2,2025-08-03
Lina Okoro,2025-06-21,Chidi Okoro,4,2025-10-09
Sem Arden,2024-12-11,Noor Arden,3,2025-12-01
EOF

cat > waitlist.py <<'EOF'
import csv
import sys


def load(path="waiting.csv"):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main(args):
    if args == ["list"]:
        for row in load():
            print(row["child"], row["days_wanted"], "days")
        return 0
    print("usage: python3 waitlist.py list")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
EOF

cat > README.md <<'EOF'
# Nursery waiting list

`waiting.csv` is exported from the office spreadsheet. `updated_on` is the last day anybody edited the row.

`python3 waitlist.py list` prints the children on the list.
EOF

cat > plans/plan-next-family.md <<'EOF'
# Plan: who is next on the waiting list

## Goal

"When a place opens up we want to see at once which family is next."

`python3 waitlist.py next` prints the child and parent who are first in line.

## Decisions

| # | Decision | Choice | Why |
|---|---|---|---|
| 1 | Who is first in line | The family that asked first, by the date they asked in `waiting.csv` | We promised parents this in writing |
| 2 | Days wanted | Not looked at | The office checks that by phone |

## Steps

### M1: the next command

- [ ] Add `next` to `waitlist.py`.

**Done when:** `python3 waitlist.py next` prints the family that asked first, and an empty list prints "nobody is waiting".
EOF
