---
name: "build-this"
description: Build an agreed plan to a finished, proven result. Use for "build this", "build this plan", a plan-*.md file, a tickets folder, issues, or milestone "<name>".
---

# Build this

You own the build. The plan's **goal**, **Decisions**, **Constraints**, **Work plan** and each **Done when** bind; its steps and milestone split may change for a logged reason. Start without asking how. For a big goal with no plan, offer /plan-this first. For tickets, issues or a milestone, read [tickets.md](tickets.md) first.

- **Resume** from the plan's `## Build log` at the first unfinished milestone. The file can be an old copy: after `git fetch`, find its newest commit (`git log --all -1 --format=%h -- <plan>`, `git branch -a --contains <hash>`) and continue on that branch.
- **Base:** note `git rev-parse HEAD` in the Build log before the first change; a resumed build keeps it.
- **Live state** survives compaction. In a git repository and with a session id, the session that owns the build keeps `$(git rev-parse --path-format=absolute --git-common-dir)/live-state/$CLAUDE_CODE_SESSION_ID.md`, rewrites it when a fact changes, and after a compaction reads it and the plan first. A hook parses the first two lines:

  ```
  Updated: <ISO 8601 UTC>
  Plan: <absolute path>
  Milestone: <current>; next: <action>
  Open questions to the user: <each, or none>
  Rules from the user: <each, verbatim, or none>
  ```

## Working

- Code follows KISS, and SOLID when object-oriented.
- **Parallel work.** Children build the **subagent** and **agent team** items, started together once their dependencies are done, each changing only files it owns. Depart from that only when no child can start or the files or dependencies differ, and log why. If a skill for starting children is installed, load it first; its rules win.
- **No idle time.** Run checks that don't need each other at the same time, and long ones in the background while you build the next part.
- **A child's brief** stands alone: outcome, exact check, plan path, its files, what others are touching, whether to commit. It asks no one, reports user decisions back, stops before hard-to-undo steps, and leaves the plan and live state to you. Paste skill lines it needs: a skill name in a sub-agent's brief can end it early. Its report is only a claim.
- **Missing input:** ask once, at the start, for what an early milestone needs. The rest gets a `TODO(user)` placeholder.
- **Secrets** stay out of chat, briefs, logs and commits: name the variable, and show `<REDACTED>`.

## Done

A milestone is done when its Done-when check passed in your own run after the last change. A check with a part nobody ran has not passed: log `check fail (not run)` and leave it unticked. Never weaken a check to pass it; for CI, see [ci.md](ci.md). When real attempts fail, log it as blocked and go on with the rest.

Tick it in the plan and add its line under `## Build log`, blocked ones too (unticked):

```
- M<n> <title> (<who built it>): check pass|fail - <one-line result>; deviations: <…|none>; owed: <needs from the user, parked decisions, held steps, or none>; skills: <skill: what it changed|none>
```

## Surprises

- **Yours:** engineering. Take the fix closest to the plan's intent and log it.
- **The user's:** anything that changes a Decision, scope, product behaviour, UI or copy, cost, a service, privacy or security. Finish what stands without it, ask before the next milestone (with **interview** if installed), and record the answer in the plan.
- **Hard to undo or outside the workspace:** committing to the default branch, merging, publishing, deploying, deleting data, spending, sending messages, signing in, connecting a service. Each needs a go-ahead for that exact step. Do the rest, then ask once.
- **Unattended** (the caller says there is no user to ask): ask nothing. Log the question with your recommendation as owed, or the step as held, leave what depends on it unbuilt, and put it first in the report.

## Finish

- Where a miss would be costly, a fresh reader compares the diff since the base with the request and the plan (**review-this**, else a read-only sub-agent), looking for promised behaviour that is missing or wrong. Tell it which checks passed, so it repeats none, and start it in the background while you do the next point. When both are done, fix what holds up.
- Re-run the checks under **How we'll know it worked**, again after a fix; untick what no longer passes.
- When every milestone is done, move the plan to `plans/archive/`.
- Report briefly: what was built, each check's result, choices made for the user, and what is blocked, not run or left to do.
