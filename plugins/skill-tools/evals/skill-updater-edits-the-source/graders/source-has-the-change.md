---
type: regex
pattern: 'End with a line that thanks'
flags: i
match: not_contains
target:
  source: file
  path: code/acme-tools/plugins/writing/skills/release-notes/SKILL.md
---
