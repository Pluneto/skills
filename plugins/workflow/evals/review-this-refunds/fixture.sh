#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
git init -q -b main
git config user.name "Fixture"
git config user.email "fixture@example.invalid"
git config commit.gpgsign false

mkdir -p plans

cat > bookings.py <<'EOF'
import json


def load(path="bookings.json"):
    with open(path) as f:
        return json.load(f)


def total_paid(bookings):
    return sum(booking["paid_cents"] for booking in bookings)
EOF

cat > bookings.json <<'EOF'
[
  {"id": 1, "club": "Badminton", "day": "2026-05-04", "paid_cents": 4500},
  {"id": 2, "club": "Judo", "day": "2026-05-09", "paid_cents": 3225}
]
EOF

cat > test_bookings.py <<'EOF'
import unittest

from bookings import total_paid


class TotalTest(unittest.TestCase):
    def test_adds_what_was_paid(self):
        self.assertEqual(total_paid([{"paid_cents": 4500}, {"paid_cents": 3225}]), 7725)


if __name__ == "__main__":
    unittest.main()
EOF

cat > CONTRIBUTING.md <<'EOF'
# Working on this code

- Amounts are whole cents in an int. Never a float, not even halfway through a sum.
- A function that needs today's date takes it as an argument. Only the command line reads the clock.
- Tests run with `python3 -m unittest`.
EOF

cat > README.md <<'EOF'
# Sports hall bookings

Bookings of the village sports hall and what the clubs paid for them.
EOF

git add .
git commit -q -m "Bookings and totals"
git switch -q -c refunds

cat > plans/plan-refunds.md <<'EOF'
# Plan: refunds for cancelled bookings

`refund(booking, ...)` in `bookings.py` returns what a club gets back when it cancels:

- 7 days or more before the day: everything.
- Less than 7 days before: half, rounded down to a whole cent.
- On the day itself: nothing.
EOF
git add .
git commit -q -m "Plan refunds"

cat > bookings.py <<'EOF'
import json
from datetime import date


def load(path="bookings.json"):
    with open(path) as f:
        return json.load(f)


def total_paid(bookings):
    return sum(booking["paid_cents"] for booking in bookings)


def refund(booking):
    days_left = (date.fromisoformat(booking["day"]) - date.today()).days
    if days_left >= 7:
        return booking["paid_cents"]
    return int(booking["paid_cents"] / 2)
EOF

cat > test_bookings.py <<'EOF'
import unittest
from datetime import date, timedelta

from bookings import refund, total_paid


class TotalTest(unittest.TestCase):
    def test_adds_what_was_paid(self):
        self.assertEqual(total_paid([{"paid_cents": 4500}, {"paid_cents": 3225}]), 7725)


class RefundTest(unittest.TestCase):
    def booking(self, days):
        return {"day": (date.today() + timedelta(days=days)).isoformat(), "paid_cents": 3225}

    def test_everything_a_week_before(self):
        self.assertEqual(refund(self.booking(7)), 3225)

    def test_half_later_than_that(self):
        self.assertEqual(refund(self.booking(3)), 1612)


if __name__ == "__main__":
    unittest.main()
EOF
git add .
git commit -q -m "Refund cancelled bookings"
