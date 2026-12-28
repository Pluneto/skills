---
name: reflect
description: End-of-session retro. Finds friction in this session and proposes a few lean edits to project notes, checks or skills. Optionally takes a focus.
disable-model-invocation: true
---

# Reflect

Find what slowed this session or needed the user without good reason, and propose the edits that prevent it next time. The best edit removes a future question to the user.

Every future session reads every line, so zero to two edits is normal, five is the limit, and a pure removal is a good edit. With a focus (`/reflect the build setup`), review only that; for another session, read its transcript from this machine's logs.

## Find the cause

Look for corrections by the user, questions the agent could have settled itself, failed commands, guesses a note would have answered, skills that misled or didn't trigger, and repeated procedures. Confirm the cause with evidence, because an unverified cause becomes a wrong instruction.

An edit survives when you can name the future situation that hits it again, what it would have prevented here, and that nothing covers it yet. If a line covers it but was missed, reword that line.

## Pick the target

- **Check** (lint rule, hook, CI job): a mistake with a fixed pattern. Wire up an existing check first.
- **`CODING_STANDARDS.md`**: a judgement about code, since reviews read it.
- **Project note**: a fact or convention, in the narrowest file that covers it. CLAUDE.md and AGENTS.md hold pointers, not content.
- **Existing skill**: a lesson that holds without this session's details.
- **New skill**: a repeated multi-step procedure that no skill could take in. It goes in the project's skills folder, by default `.claude/skills/`.

Keep every confirmation for deleting, sending, spending or publishing. No secrets or personal data.

## Get approval, then apply

Show each edit like this, plus one line on what you dropped:

**Edit N: short title**
- **Problem**: what happened, and why it will recur.
- **Change**: target file and exact text, as add / replace X with Y / remove.
- **Net effect**: what it merges, replaces or removes.

Ask per edit: apply, adjust or drop, worded so "yes" accepts your recommendation. Apply only what the user approved, then say what changed where.

Skill edits go to skill-updater with their evidence, new skills to skill-creator. Without those, edit the source yourself, never the copies under `~/.claude/plugins/`, and ask before a commit or push.

Skills from `pluneto-skills` (`<plugin>:<skill>`) are the exception: change nothing, and write the user a prompt as [pluneto-prompt.md](pluneto-prompt.md) says.
