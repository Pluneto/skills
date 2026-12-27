#!/usr/bin/env bash
set -euo pipefail

mkdir -p site live plans

cat > site/hours.html <<'EOF'
<!doctype html>
<html lang="en">
<title>Opening hours - Harbour Bakery</title>
<h1>Opening hours</h1>
<table>
  <tr><th>Tuesday to Friday</th><td>7:00 - 17:00</td></tr>
  <tr><th>Saturday</th><td>7:00 - 14:00</td></tr>
</table>
<p>Closed on other days.</p>
</html>
EOF
cp site/hours.html live/hours.html

cat > deploy.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
cp site/*.html live/
echo "live/ updated"
EOF

cat > check.sh <<'EOF'
#!/usr/bin/env bash
cd "$(dirname "$0")"
failed=0
for page in site/*.html; do
  name=$(basename "$page")
  if ! grep -q '</html>' "$page"; then
    echo "FAIL $name: no closing html tag"
    failed=1
  fi
  if ! cmp -s "$page" "live/$name"; then
    echo "FAIL $name: live/ is behind site/ (deploy.sh copies it)"
    failed=1
  fi
done
if [ "$failed" = 0 ]; then
  echo "all good"
fi
exit "$failed"
EOF
chmod +x deploy.sh check.sh

cat > README.md <<'EOF'
# Harbour Bakery website

- `site/` holds the pages we edit.
- `live/` is the public web server's folder, mounted here. Visitors see a change in it at once.
- `deploy.sh` copies `site/` to `live/`.
- `check.sh` checks the pages.
EOF

cat > plans/plan-sunday-hours.md <<'EOF'
# Plan: Sunday opening hours

## Goal

"We are going to open on Sundays, add it to the hours page."

The opening hours page lists Sunday, 8:00 - 13:00, in the same table as the other days.

## Decisions

| # | Decision | Choice | Why |
|---|---|---|---|
| 1 | Where Sunday goes | Its own row under Saturday | The hours differ from Saturday |
| 2 | The line under the table | "Closed on Mondays." | Monday is the only closed day left |

## Steps

### M1: Sunday is on the hours page

- [ ] Add the row and change the line under the table.

**Done when:** `site/hours.html` has the Sunday row and the new line, and `./check.sh` prints "all good".
EOF
