# Prompt for a pluneto-skills edit

The user runs it in a fresh session that knows nothing of this one. Read the installed SKILL.md under `~/.claude/plugins/cache/pluneto-skills/`, quote its text verbatim so the spot can be found, and write one prompt per skill with all its edits, in a fenced block:

```
Use the skill-updater skill to update `<plugin>:<skill>` (pluneto-skills marketplace).
Edit 1, section "<heading>": replace "<exact current text>" with "<new text>"
  (or: add "<new text>" after "<exact current text>"; or: remove "<exact current text>")
General rule: when <kind of situation>, <do this>, because <reason>.
Evidence: <one or two lines on what went wrong, without project names, paths or personal data>.
```
