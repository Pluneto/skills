---
name: skill-updater
description: Edit, fix or slim down a skill, AGENTS.md or CLAUDE.md. Use when the user wants one changed or trimmed, or when /reflect hands over an approved edit.
---

# Skill Updater

Make the smallest edit that improves the file for every task it serves, in its real source. The user judges it by using it, so run no test prompts or benchmarks unless asked. New skills are skill-creator's job.

## Find the source

- **Plugin skill** (`plugin:skill`): everything under `~/.claude/plugins/` is a managed copy that updates overwrite, even `marketplaces/`, which is a git clone with the right remote. Edit the source clone outside `~/.claude/`: `find ~ -maxdepth 5 -path '*/.claude-plugin/marketplace.json' -not -path '*/.claude/*'`, then `git remote -v`. `pluneto-skills` is `Pluneto/skills`, with skills at `plugins/<plugin>/skills/<name>/`. Pull first. No clone: ask where it is.
- **claude.ai skill** (read-only, under `/mnt/skills/` or `~/.claude/skills/synced/`): deliver a `.skill` file as [claude-ai-skill.md](claude-ai-skill.md) says. If a plugin holds the same skill, edit the plugin; if the project does, edit both.
- **Project skill or notes**: edit in place.

## Edit

- A shared skill gets only what still holds without this session's details. Propose the rest as a project note.
- **No-op test**, sentence by sentence: does it change behaviour versus the model's default? If not, delete the whole sentence.
- One place per rule. Leave out what the repo or `--help` shows; keep the unwritten convention, the reason, the trap.
- Reword, move or delete before adding. A new line is a short instruction with its reason, saying what to do rather than what to avoid.
- Give a default instead of a question to the user, but keep every confirmation for deleting, sending, spending or publishing.
- What only some runs need goes in a sibling file. The line pointing there decides whether it is opened, so it names the case.
- A description loads in every session: what it does and when, each trigger once. `disable-model-invocation: true` makes it free, but then no other skill can call it.
- Keep `name` and the folder name, or the installed copy isn't replaced. No secrets or personal data.

## Slim down

State the skill's purpose in two sentences, then numbered cuts, biggest first, each with **Cut** (what, where, saving), **Pros** and **Cons**. Be bold, because the user decides every cut: apply only the accepted ones.

## Deliver

An edit approved in /reflect needs no second approval, but a commit or push always needs its own yes: show the diff and ask.

For `pluneto-skills`, follow the README's "Edit a skill"; without its `scripts/bump <plugin>`, installed copies never update. If the hook fails, report it and stop (never `--no-verify`). Once pushed, `/plugin marketplace update pluneto-skills` and `/reload-plugins` load it.

Report what changed and where.
