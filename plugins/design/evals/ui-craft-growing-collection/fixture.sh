set -e
cat > style.css <<'EOF'
:root {
  --ink: #1f2a30;
  --muted: #5d6b73;
  --line: #d9e0e3;
  --paper: #ffffff;
  --ground: #f5f7f8;
  --accent: #0b6e69;
  --warn: #a8480b;
  --radius: 6px;
  --space: 8px;
}
body { margin: 0; font: 15px/1.5 system-ui, sans-serif; color: var(--ink); background: var(--ground); }
header { padding: calc(var(--space) * 2) calc(var(--space) * 3); background: var(--paper); border-bottom: 1px solid var(--line); }
header a { margin-right: calc(var(--space) * 2); color: var(--accent); }
main { max-width: 1040px; margin: 0 auto; padding: calc(var(--space) * 3); }
.button { padding: var(--space) calc(var(--space) * 2); border: 0; border-radius: var(--radius); background: var(--accent); color: var(--paper); font: inherit; }
EOF
cat > settings.html <<'EOF'
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Settings</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header><a href="projects.html">Projects</a><a href="settings.html">Settings</a></header>
<main>
<h1>Settings</h1>
<p><label>Studio name <input value="Studio Lijn"></label></p>
<button class="button">Save</button>
</main>
</body>
</html>
EOF
cat > projects.js <<'EOF'
const PROJECTS = [
  { name: "Harbour signs", summary: "Wayfinding for the new ferry terminal", owner: "Noor", status: "active", progress: 65, added: "2026-09-07" },
  { name: "Museum app", summary: "Audio tour for the winter exhibition", owner: "Tom", status: "active", progress: 40, added: "2026-09-14" },
  { name: "Bakery rebrand", summary: "Logo, bags and shop window", owner: "Iris", status: "done", progress: 100, added: "2026-09-16" },
  { name: "City map", summary: "Printed map with walking routes", owner: "Noor", status: "waiting", progress: 20, added: "2026-09-28" },
  { name: "Annual report", summary: "Report and charts for the water board", owner: "Sam", status: "active", progress: 80, added: "2026-10-05" },
  { name: "Theatre posters", summary: "Six posters for the spring season", owner: "Iris", status: "active", progress: 30, added: "2026-10-12" },
  { name: "School website", summary: "New site for three primary schools", owner: "Tom", status: "waiting", progress: 10, added: "2026-10-19" },
  { name: "Wine labels", summary: "Labels for a small vineyard", owner: "Sam", status: "done", progress: 100, added: "2026-10-26" },
  { name: "Festival identity", summary: "Look and feel for a jazz festival", owner: "Noor", status: "active", progress: 55, added: "2026-11-09" },
  { name: "Clinic forms", summary: "Clearer intake forms for patients", owner: "Iris", status: "active", progress: 70, added: "2026-11-16" },
  { name: "Bike shop site", summary: "Online appointments for repairs", owner: "Tom", status: "waiting", progress: 0, added: "2026-11-30" },
  { name: "Cookbook", summary: "Layout for 80 recipes", owner: "Sam", status: "active", progress: 15, added: "2026-12-07" }
];
EOF
