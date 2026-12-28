set -e
mkdir -p .claude docs/agents plans/archive src
cat > .claude/settings.json <<'EOF'
{
  "extraKnownMarketplaces": {
    "pluneto-skills": { "source": { "source": "github", "repo": "Pluneto/skills" } }
  },
  "enabledPlugins": {
    "workflow@pluneto-skills": true,
    "ux@pluneto-skills": true
  }
}
EOF
cat > CLAUDE.md <<'EOF'
# Allotment planner

Plans which vegetables go in which bed.

- Turn a finished plan into tickets with `/workflow:to-tickets`.
- Beds are numbered from the gate.
EOF
cat > docs/agents/issue-tracker.md <<'EOF'
# Issue tracker: local Markdown

Plans and tickets for this repo live as Markdown files under `plans/`.

## Ticket lines

Each ticket file starts with `Who:`, `Blocked by:` and `Status:`.

## Conventions

- Tickets: one file per ticket at `plans/<slug>/tickets/NN-<slug>.md`.
- Run wayfinder first when the way to a goal isn't clear, and keep its map at `plans/<slug>/map.md`.
EOF
cat > src/beds.py <<'EOF'
BEDS = {1: "beans", 2: "leeks", 3: "potatoes"}
EOF
touch plans/archive/.gitkeep
git init -q -b main
git add .
git -c user.name=dev -c user.email=dev@example.com commit -q -m "Bed plan"
