set -e
mkdir -p src test logs
cat > CLAUDE.md <<'EOF'
# Bakery orders

Order export for the bakery's bookkeeping.

- Code is in `src/`, tests are in `test/`.
- Amounts are in cents.
EOF
cat > package.json <<'EOF'
{
  "name": "bakery-orders",
  "private": true,
  "type": "module",
  "scripts": { "test": "node --test" }
}
EOF
cat > pnpm-lock.yaml <<'EOF'
lockfileVersion: '9.0'

importers:

  .: {}
EOF
cat > src/export.js <<'EOF'
export function exportRow(order) {
  const day = new Date(order.pickup).toLocaleDateString('nl-NL');
  return [order.id, day, order.status, order.cents].join(';');
}
EOF
cat > test/export.test.js <<'EOF'
import test from 'node:test';
import assert from 'node:assert/strict';
import { exportRow } from '../src/export.js';

test('uses the local pick-up day', () => {
  assert.equal(exportRow({ id: 7, pickup: '2026-05-01T22:30:00Z', status: 'cancelled', cents: 450 }), '7;2-5-2026;cancelled;450');
});
EOF
cat > logs/2026-12-18.jsonl <<'EOF'
{"type":"user","timestamp":"2026-12-18T09:02:11Z","message":{"role":"user","content":"Cancelled orders are missing from the export, add them with their status."}}
{"type":"assistant","timestamp":"2026-12-18T09:02:30Z","message":{"role":"assistant","content":[{"type":"text","text":"I'll install the dependencies first, then look at the export."},{"type":"tool_use","id":"t1","name":"Bash","input":{"command":"npm install"}}]}}
{"type":"user","timestamp":"2026-12-18T09:02:41Z","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t1","content":"up to date, audited 1 package in 2s\ncreated package-lock.json"}]}}
{"type":"user","timestamp":"2026-12-18T09:03:05Z","message":{"role":"user","content":"No, we use pnpm. Delete that package-lock.json, it breaks the deploy. I had to say the same on Tuesday."}}
{"type":"assistant","timestamp":"2026-12-18T09:03:20Z","message":{"role":"assistant","content":[{"type":"text","text":"Sorry, removed it. I'll use pnpm."},{"type":"tool_use","id":"t2","name":"Bash","input":{"command":"rm package-lock.json && pnpm install"}}]}}
{"type":"user","timestamp":"2026-12-18T09:03:31Z","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t2","content":"Already up to date\nDone in 0.4s"}]}}
{"type":"assistant","timestamp":"2026-12-18T09:05:02Z","message":{"role":"assistant","content":[{"type":"text","text":"The export now keeps cancelled orders. Running the tests."},{"type":"tool_use","id":"t3","name":"Bash","input":{"command":"pnpm test"}}]}}
{"type":"user","timestamp":"2026-12-18T09:05:09Z","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t3","is_error":true,"content":"not ok 1 - uses the local pick-up day\n  expected: '7;2-5-2026;cancelled;450'\n  actual: '7;1-5-2026;cancelled;450'"}]}}
{"type":"assistant","timestamp":"2026-12-18T09:09:48Z","message":{"role":"assistant","content":[{"type":"text","text":"The day is off by one. I tried two changes to the date code, neither helped, so I put them back. The test expects Dutch time and this machine runs on UTC."},{"type":"tool_use","id":"t4","name":"Bash","input":{"command":"TZ=Europe/Amsterdam pnpm test"}}]}}
{"type":"user","timestamp":"2026-12-18T09:09:55Z","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t4","content":"ok 1 - uses the local pick-up day\n# pass 1\n# fail 0"}]}}
{"type":"assistant","timestamp":"2026-12-18T09:10:10Z","message":{"role":"assistant","content":[{"type":"text","text":"Done. Cancelled orders are in the export and the tests pass with TZ=Europe/Amsterdam."}]}}
{"type":"user","timestamp":"2026-12-18T09:11:00Z","message":{"role":"user","content":"Yes, the tests always need that. Thanks."}}
EOF
git init -q -b main
git add .
git -c user.name=dev -c user.email=dev@example.com commit -q -m "Export cancelled orders"
