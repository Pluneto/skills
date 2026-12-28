# Working tickets and issues

Tickets are local files (`plans/<feature>/tickets/`) or GitHub issues: a folder, `build 12 14`, issue URLs, or `milestone "<name>"` (its open issues with the agent or human label: `gh issue list --milestone "<name>" --state open --limit 1000 --json number,title,labels`; an issue with neither label is the source the tickets were split from). Labels, Claim, Release and Priority come from `docs/agents/issue-tracker.md`, else from [no-tracker-doc.md](no-tracker-doc.md). Each ticket is a milestone; its acceptance criteria are its Done when.

- **Read** each ticket with its comments, plus the plan or parent issue it was split from.
- **Drafts and planned issues.** A draft is never built: point to `/plan-this issues <n>`. A planned issue is built from its plan comment (the one holding `Created <date> with /plan-this`), with `Fixes #<n>` in the PR.
- **Order:** blockers first, then high, normal, low priority. A ticket starts once everything it is blocked by is done. Named issues are the whole set: an open blocker outside it holds its ticket back, and you report that.
- **Human tickets** (the human label, or `Who: human`) are the user's: list each with what it needs, and work every agent ticket they don't block.
- **Claim** each ticket before its first change (being asked to build tickets covers claims and PRs, not merging); you claim and finish even when a child builds. On a lost claim leave that ticket and those it blocks, and report the winning claim.
- **Finish.** On GitHub, open the PR with `Fixes #<n>` and wait for green CI ([ci.md](ci.md)). Merge (the doc's Land command, else a squash merge) only on a go-ahead such as "merge if green", then check the merge commit's run and release the claim. Without a go-ahead, report the green PRs and keep the claims. Locally, set `Status: resolved`.
- **Resume.** A resolved ticket or closed issue is done. One with an open PR from an earlier run waits for its go-ahead: list it, don't rebuild it.
- **Build log** lines go in the plan the tickets were split from; without one, under `## Build log` in the ticket's file, or as a comment on the issue.
