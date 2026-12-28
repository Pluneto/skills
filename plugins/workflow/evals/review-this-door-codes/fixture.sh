#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
git init -q -b main
git config user.name "Fixture"
git config user.email "fixture@example.invalid"
git config commit.gpgsign false

cat > README.md <<'EOF'
# Door codes

Sends each club that booked the hall the code for the front door, one day ahead.
EOF

cat > codes.py <<'EOF'
def message(booking, code):
    return f"{booking['club']}: the door code for {booking['day']} is {code}."
EOF
git add .
git commit -q -m "Door code message"

cat > send.py <<'EOF'
import json
import os
import urllib.request

from codes import message


def send(booking, code):
    body = json.dumps({"to": booking["phone"], "text": message(booking, code)}).encode()
    request = urllib.request.Request(os.environ["SMS_URL"], body)
    request.add_header("Authorization", "Bearer " + os.environ["SMS_TOKEN"])
    return urllib.request.urlopen(request).status == 200


def send_all(bookings, codes):
    for booking in bookings:
        send(booking, codes[0])
EOF

cat > .env <<'EOF'
SMS_URL=https://sms.example.invalid/send
SMS_TOKEN=hall-7f3kq9-not-a-real-token
EOF
