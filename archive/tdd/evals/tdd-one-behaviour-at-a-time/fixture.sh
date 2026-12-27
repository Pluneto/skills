set -e
cat > fees.py <<'EOF'
from datetime import timedelta


def due_date(borrowed_on, weeks=3):
    return borrowed_on + timedelta(weeks=weeks)
EOF
cat > test_fees.py <<'EOF'
import unittest
from datetime import date

from fees import due_date


class DueDateTests(unittest.TestCase):
    def test_a_loan_is_due_after_three_weeks(self):
        self.assertEqual(due_date(date(2026, 3, 2)), date(2026, 3, 23))


if __name__ == "__main__":
    unittest.main()
EOF
cat > README.md <<'EOF'
# Library loans

Run the tests with `python3 -m unittest`.
EOF
git init -q -b main
git add .
git -c user.name=dev -c user.email=dev@example.com commit -q -m "Loan due dates"
