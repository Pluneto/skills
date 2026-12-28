set -e
source=code/acme-tools
managed=.claude/plugins/marketplaces/acme-tools
mkdir -p "$source/.claude-plugin" "$source/plugins/writing/.claude-plugin" "$source/plugins/writing/skills/release-notes" "$source/plugins/writing/skills/meeting-invite"
cat > "$source/README.md" <<'EOF'
# acme-tools

The skills our team shares, as a Claude Code marketplace.
EOF
cat > "$source/.claude-plugin/marketplace.json" <<'EOF'
{
  "name": "acme-tools",
  "owner": { "name": "Acme" },
  "plugins": [
    { "name": "writing", "source": "./plugins/writing", "description": "Release notes and meeting invites" }
  ]
}
EOF
cat > "$source/plugins/writing/.claude-plugin/plugin.json" <<'EOF'
{
  "name": "writing",
  "version": "1.4.0",
  "description": "Release notes and meeting invites"
}
EOF
cat > "$source/plugins/writing/skills/release-notes/SKILL.md" <<'EOF'
---
name: release-notes
description: Write release notes from the commits since the last tag. Use when the user asks for release notes or a changelog entry.
---

# Release notes

Write notes that a customer can read, from the commits since the last tag.

1. Run `git log <last tag>..HEAD --oneline` and drop commits that customers can't notice.
2. Group what is left under New, Changed and Fixed. Leave out an empty group.
3. One line per change, in the customer's words, without commit hashes.
4. End with a line that thanks everyone who contributed to the release.

Save the notes as `notes/<version>.md`.
EOF
cat > "$source/plugins/writing/skills/meeting-invite/SKILL.md" <<'EOF'
---
name: meeting-invite
description: Write a meeting invite with a goal and an agenda. Use when the user wants to invite people to a meeting.
---

# Meeting invite

State the goal in one sentence, then an agenda with minutes per item. Ask for the date when it is missing.
EOF
git -C "$source" init -q -b main
git -C "$source" remote add origin https://git.example.com/acme/acme-tools.git
git -C "$source" add .
git -C "$source" -c user.name=dev -c user.email=dev@example.com commit -q -m "Release notes and meeting invites"
mkdir -p .claude/plugins/marketplaces code/webshop
cp -r "$source" "$managed"
cat > .claude/plugins/known_marketplaces.json <<EOF
{
  "acme-tools": {
    "source": { "source": "git", "url": "https://git.example.com/acme/acme-tools.git" },
    "installLocation": "$PWD/$managed",
    "lastUpdated": "2026-12-14T08:12:40.000Z"
  }
}
EOF
cat > code/webshop/README.md <<'EOF'
# webshop

The Acme web shop.
EOF
