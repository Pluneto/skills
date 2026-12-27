set -e
cat > style.css <<'EOF'
:root {
  --ink: #22262b;
  --muted: #606a75;
  --line: #dcdfe3;
  --paper: #ffffff;
  --ground: #f6f6f4;
  --accent: #1f5fa8;
  --warn: #b3400e;
  --radius: 6px;
  --space: 8px;
}
body { margin: 0; font: 15px/1.5 system-ui, sans-serif; color: var(--ink); background: var(--ground); }
header { padding: calc(var(--space) * 2) calc(var(--space) * 3); background: var(--paper); border-bottom: 1px solid var(--line); }
header a { margin-right: calc(var(--space) * 2); color: var(--accent); }
main { max-width: 960px; margin: 0 auto; padding: calc(var(--space) * 3); }
table { width: 100%; border-collapse: collapse; background: var(--paper); }
th, td { padding: var(--space); border-bottom: 1px solid var(--line); text-align: left; }
.button { padding: var(--space) calc(var(--space) * 2); border: 0; border-radius: var(--radius); background: var(--accent); color: var(--paper); font: inherit; }
EOF
cat > planning.html <<'EOF'
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Planning</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header><a href="planning.html">Planning</a><a href="waiting.html">Waiting time</a></header>
<main>
<h1>Planning</h1>
<table>
<tr><th>Mechanic</th><th>Days this week</th></tr>
<tr><td>Jo</td><td>Monday to Friday</td></tr>
<tr><td>Mika</td><td>Monday to Thursday</td></tr>
</table>
<p><button class="button">Add a mechanic</button></p>
</main>
</body>
</html>
EOF
cat > waiting.js <<'EOF'
const WEEKS = [
  { week: "2026-09-07", averageDays: 4, repairsIn: 41, repairsDone: 42, mechanics: 3 },
  { week: "2026-09-14", averageDays: 4, repairsIn: 39, repairsDone: 40, mechanics: 3 },
  { week: "2026-09-21", averageDays: 3, repairsIn: 38, repairsDone: 41, mechanics: 3 },
  { week: "2026-09-28", averageDays: 4, repairsIn: 42, repairsDone: 40, mechanics: 3 },
  { week: "2026-10-05", averageDays: 5, repairsIn: 40, repairsDone: 29, mechanics: 2 },
  { week: "2026-10-12", averageDays: 6, repairsIn: 41, repairsDone: 28, mechanics: 2 },
  { week: "2026-10-19", averageDays: 8, repairsIn: 39, repairsDone: 30, mechanics: 2 },
  { week: "2026-10-26", averageDays: 9, repairsIn: 40, repairsDone: 28, mechanics: 2 },
  { week: "2026-11-02", averageDays: 11, repairsIn: 38, repairsDone: 29, mechanics: 2 },
  { week: "2026-11-09", averageDays: 12, repairsIn: 41, repairsDone: 30, mechanics: 2 }
];
EOF
