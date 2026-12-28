#!/usr/bin/env bash
set -euo pipefail

mkdir -p .github/workflows

cat > .env.example <<'EOF'
PRINTSHOP_CUSTOMER_ID=
PRINTSHOP_API_KEY=
PRINTSHOP_WEBHOOK_SECRET=
EOF

cat > send.py <<'EOF'
import json
import os
import urllib.request


def send(order):
    request = urllib.request.Request(
        "https://portal.brightwell-print.example/api/orders",
        data=json.dumps({"customer": os.environ["PRINTSHOP_CUSTOMER_ID"], **order}).encode(),
        headers={"Authorization": "Bearer " + os.environ["PRINTSHOP_API_KEY"]},
    )
    with urllib.request.urlopen(request) as response:
        return json.load(response)
EOF

cat > .github/workflows/postcards.yml <<'EOF'
name: Send postcards
on:
  schedule:
    - cron: "0 6 1 * *"
jobs:
  send:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python3 -c "import send; send.send({'batch': 'monthly'})"
        env:
          PRINTSHOP_CUSTOMER_ID: ${{ vars.PRINTSHOP_CUSTOMER_ID }}
          PRINTSHOP_API_KEY: ${{ secrets.PRINTSHOP_API_KEY }}
EOF

cat > README.md <<'EOF'
# Postcards

Sends our monthly postcards to Brightwell Print, the shop around the corner that prints them.
The keys come from their customer portal, https://portal.brightwell-print.example.
On your own machine they live in `.env`; the monthly run on GitHub has its own copies.
EOF
