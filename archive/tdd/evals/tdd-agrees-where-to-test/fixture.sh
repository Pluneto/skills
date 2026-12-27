set -e
cat > README.md <<'EOF'
# Court bookings

`web.py` answers the requests of the site, `bookings.py` holds the rules and `store.py` keeps the bookings.

There are no tests yet. Python's own `unittest` is fine.
EOF
cat > store.py <<'EOF'
class Store:
    def __init__(self):
        self.rows = []

    def add(self, member, court, day):
        self.rows.append({"id": len(self.rows) + 1, "member": member, "court": court, "day": day, "cancelled": False})
        return self.rows[-1]

    def get(self, booking_id):
        return self.rows[booking_id - 1]

    def on(self, court, day):
        return [r for r in self.rows if r["court"] == court and r["day"] == day and not r["cancelled"]]

    def of(self, member):
        return [r for r in self.rows if r["member"] == member and not r["cancelled"]]
EOF
cat > bookings.py <<'EOF'
class Refused(Exception):
    pass


def book(store, member, court, day, today):
    if day < today:
        raise Refused("That day is over.")
    if store.on(court, day):
        raise Refused("This court is taken.")
    return store.add(member, court, day)


def cancel(store, booking_id):
    store.get(booking_id)["cancelled"] = True
EOF
cat > web.py <<'EOF'
from datetime import date

from bookings import Refused, book, cancel


def handle(store, method, path, form, member, today=None):
    today = today or date.today()
    if method == "POST" and path == "/bookings":
        try:
            booking = book(store, member, form["court"], date.fromisoformat(form["day"]), today)
        except Refused as refused:
            return 409, {"error": str(refused)}
        return 201, {"id": booking["id"]}
    if method == "DELETE" and path.startswith("/bookings/"):
        cancel(store, int(path.rsplit("/", 1)[1]))
        return 204, {}
    return 404, {"error": "Not found"}
EOF
git init -q -b main
git add .
git -c user.name=dev -c user.email=dev@example.com commit -q -m "Court bookings"
