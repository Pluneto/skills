set -e
cat > rules.md <<'EOF'
# Lending rules for the tool library

Neighbours borrow tools from the shed. We start with one drill.

- A free tool can be reserved. It is held for 2 days, then it is free again.
- Only the person who reserved it can pick it up. A free tool can also be picked up without reserving.
- A loan is 7 days. It can be extended once by 7 days, unless somebody is waiting.
- When a tool is reserved or lent out, others can join the waiting list. When it comes back, it is held for the first in line.
- Someone with a late tool can't reserve or borrow anything until it is back.
EOF
git init -q -b main
git add .
git -c user.name=dev -c user.email=dev@example.com commit -q -m "Lending rules"
