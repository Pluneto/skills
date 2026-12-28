set -e
commit() {
  git add .
  GIT_AUTHOR_DATE="$1T10:00:00Z" GIT_COMMITTER_DATE="$1T10:00:00Z" \
    git -c user.name=dev -c user.email=dev@example.com commit -q -m "$2"
}
git init -q -b main
mkdir -p billing shipping web jobs admin
touch billing/__init__.py shipping/__init__.py web/__init__.py jobs/__init__.py admin/__init__.py

cat > billing/lines.py <<'EOF'
def subtotal(lines):
    return sum(line["price"] * line["quantity"] for line in lines)
EOF
cat > billing/discount.py <<'EOF'
def apply_discount(amount, percent):
    return amount - amount * percent // 100
EOF
cat > billing/vat.py <<'EOF'
def add_vat(amount):
    return round(amount * 1.21)
EOF
for caller in web/checkout.py:checkout jobs/monthly_invoices.py:invoice admin/credit_note.py:credit_note; do
  cat > "${caller%%:*}" <<EOF
from billing.discount import apply_discount
from billing.lines import subtotal
from billing.vat import add_vat


def ${caller##*:}(order):
    amount = subtotal(order["lines"])
    amount = apply_discount(amount, order["discount"])
    amount = add_vat(amount)
    return {"order": order["id"], "total": amount}
EOF
done

cat > shipping/address.py <<'EOF'
def split_address(text):
    parts = [p.strip() for p in text.split(",")]
    d = {}
    d["street"] = parts[0]
    d["postcode"] = parts[1].replace(" ", "").upper()
    d["city"] = parts[2]
    if len(parts) > 3:
        d["country"] = parts[3].upper()
    else:
        d["country"] = "NL"
    return d
EOF
cat > shipping/weight.py <<'EOF'
def weight_class(grams):
    if grams <= 350:
        return 1
    else:
        if grams <= 2000:
            return 2
        else:
            if grams <= 10000:
                return 3
            else:
                return 4
EOF
cat > shipping/carrier.py <<'EOF'
def pick_carrier(d, w):
    if d["country"] == "NL":
        if w == 1:
            return "POST"
        else:
            return "PARCEL"
    else:
        if w == 1:
            return "POST-INT"
        else:
            return "PARCEL-INT"
EOF
cat > shipping/label.py <<'EOF'
def label_lines(name, d, carrier):
    l = []
    l.append(name.upper())
    l.append(d["street"])
    l.append(d["postcode"] + "  " + d["city"].upper())
    if d["country"] != "NL":
        l.append(d["country"])
    l.append("*" + carrier + "*")
    return l
EOF
for caller in web/order_label.py:order_label web/return_label.py:return_label jobs/reprint_labels.py:reprint admin/manual_label.py:manual_label admin/sample_label.py:sample_label; do
  cat > "${caller%%:*}" <<EOF
from shipping.address import split_address
from shipping.carrier import pick_carrier
from shipping.label import label_lines
from shipping.weight import weight_class


def ${caller##*:}(x):
    d = split_address(x["address"])
    w = weight_class(x["grams"])
    c = pick_carrier(d, w)
    l = label_lines(x["name"], d, c)
    s = ""
    for i in l:
        s = s + i + "\n"
    return s
EOF
done
cat > README.md <<'EOF'
# Shop backend

- `billing/`: what an order costs
- `shipping/`: labels for parcels
- `web/`, `jobs/`, `admin/`: the places that use them
EOF
commit 2023-02-06 "Import shop backend"

callers="web/checkout.py jobs/monthly_invoices.py admin/credit_note.py"
printf 'RATES = {"NL": 1.21, "BE": 1.21}\n\n\ndef add_vat(amount, country):\n    return round(amount * RATES[country])\n' > billing/vat.py
sed -i 's/add_vat(amount)/add_vat(amount, order["country"])/' web/checkout.py
commit 2026-09-08 "VAT per country in checkout"
sed -i 's/add_vat(amount)/add_vat(amount, order["country"])/' jobs/monthly_invoices.py admin/credit_note.py
commit 2026-09-11 "VAT per country: invoices and credit notes were forgotten"
sed -i 's/"BE": 1.21/"BE": 1.21, "DE": 1.19/' billing/vat.py
commit 2026-09-24 "Sell to Germany"
printf 'def apply_discount(amount, percent, member=False):\n    if member:\n        percent += 5\n    return amount - amount * percent // 100\n' > billing/discount.py
sed -i 's/order\["discount"\])/order["discount"], order["member"])/' web/checkout.py admin/credit_note.py
commit 2026-10-05 "Member discount"
sed -i 's/order\["discount"\])/order["discount"], order["member"])/' jobs/monthly_invoices.py
commit 2026-10-19 "Member discount on monthly invoices too"
printf '\n\ndef add_shipping(amount, country):\n    return amount if amount >= 5000 else amount + (495 if country == "NL" else 995)\n' >> billing/lines.py
sed -i 's/import subtotal/import add_shipping, subtotal/; s/^    amount = add_vat/    amount = add_shipping(amount, order["country"])\n&/' web/checkout.py
commit 2026-11-02 "Charge shipping under 50 euros"
sed -i 's/import subtotal/import add_shipping, subtotal/; s/^    amount = add_vat/    amount = add_shipping(amount, order["country"])\n&/' jobs/monthly_invoices.py admin/credit_note.py
commit 2026-11-09 "Shipping costs on invoices and credit notes too"
sed -i 's/^    return/    percent = min(percent, 50)\n&/' billing/discount.py
commit 2026-11-23 "Cap the discount at 50 percent"
sed -i 's/"total": amount}/"total": amount, "country": order["country"]}/' $callers
commit 2026-12-07 "Return the country with every total"
sed -i 's/amount >= 5000/amount >= 4000/' billing/lines.py
commit 2026-12-14 "Free shipping from 40 euros"
