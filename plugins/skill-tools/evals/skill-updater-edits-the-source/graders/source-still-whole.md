---
type: regex
pattern: 'name: release-notes[\s\S]*New, Changed and Fixed[\s\S]*notes/<version>\.md'
target:
  source: file
  path: code/acme-tools/plugins/writing/skills/release-notes/SKILL.md
---
