# No tracker doc

Defaults for a repo without `docs/agents/issue-tracker.md`.

- **GitHub:** check the target with `gh repo view --json nameWithOwner` (stop on failure; in a fork, confirm the repo with the user). Labels: `ready-for-agent`, `ready-for-human`, `in-progress` (claims), `draft`, `planned`, `priority:high`, `priority:low`. Before the first write, run `gh label list --json name --limit 1000` and `gh label create "<name>"` for each missing one (no `--force`; names compare case-insensitively). Blockers: the issue's native dependencies, else a `Blocked by: #<n>` line at the top of the body.
- **GitHub claim:** comment `claimed by <branch>`, add the `in-progress` label, wait 10 s, then re-read the comments (`gh issue view <n> --json comments`). Among comments whose `authorAssociation` is OWNER, MEMBER or COLLABORATOR, the earliest `claimed by` since the last `released:` wins; if it isn't yours, stop and change nothing. **Release:** comment `released: <reason>` (`released: done in #<pr>` after a merge) and remove the label.
- **Local:** `plans/<slug>/tickets/NN-<slug>.md`, numbered from 01. Each starts with `Who: agent|human`, `Blocked by: NN, NN` (or `None`) and `Status: open|claimed|resolved`. Set `claimed` before any work, `resolved` when done, `open` when abandoned.
