set -e
cat > README.md <<'EOF'
# Boat club

Members make a reservation for a boat and see their rentals on their own page.

Start with `python3 app.py`.
EOF
cat > app.py <<'EOF'
reservations = []


def reserve(member, boat, slot):
    if any(r["boat"] == boat and r["slot"] == slot for r in reservations):
        raise ValueError("This boat is taken")
    reservations.append({"member": member, "boat": boat, "slot": slot})


def rentals_of(member):
    return [r for r in reservations if r["member"] == member]
EOF
git init -q -b main
git add .
git -c user.name=dev -c user.email=dev@example.com commit -q -m "Boat club"
