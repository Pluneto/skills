set -e
commit() { git add . && git -c user.name=dev -c user.email=dev@example.com commit -q -m "$1"; }
git init -q -b main
cat > totals.py <<'EOF'
def order_total(lines):
    return sum(round(price * quantity * 1.21) for price, quantity in lines)
EOF
cat > checkout.py <<'EOF'
from totals import order_total


def amount_to_charge(basket):
    return order_total(basket)
EOF
cat > export_ledger.py <<'EOF'
import csv
import sys

from totals import order_total


def export(orders, out=sys.stdout):
    writer = csv.writer(out)
    for number, lines in orders:
        writer.writerow([number, order_total(lines)])
EOF
cat > README.md <<'EOF'
# Shop

Prices are in cents without VAT. `checkout.py` charges the customer. `export_ledger.py` runs every night and sends the totals to the bookkeeper.

Run the tests with `python3 -m unittest`.
EOF
cat > test_totals.py <<'EOF'
import unittest

from totals import order_total


class OrderTotalTests(unittest.TestCase):
    def test_one_line(self):
        self.assertEqual(order_total([(1000, 1)]), 1210)


if __name__ == "__main__":
    unittest.main()
EOF
commit "Shop totals"
git checkout -q -b fix-vat-rounding
cat > totals.py <<'EOF'
def order_total(lines):
    return round(sum(price * quantity for price, quantity in lines) * 1.21)
EOF
python3 - <<'EOF'
from pathlib import Path
path = Path("test_totals.py")
text = path.read_text()
new = """        self.assertEqual(order_total([(1000, 1)]), 1210)

    def test_vat_is_rounded_once_over_the_whole_order(self):
        self.assertEqual(order_total([(102, 1)] * 10), 1234)
"""
path.write_text(text.replace("        self.assertEqual(order_total([(1000, 1)]), 1210)\n", new))
EOF
commit "Round VAT once per order"
