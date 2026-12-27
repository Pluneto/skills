# Issue tracker doc

`docs/agents/issue-tracker.md` tells build-this, plan-this and dispatch where tickets live. It comes from [issue-tracker-github.md](issue-tracker-github.md) or [issue-tracker-local.md](issue-tracker-local.md). An existing doc keeps its own values in every field: only what is missing gets the template's default.

## Choose

Ask where tickets live: **GitHub Issues** or **local files under `plans/`**. Recommend what an existing doc names, else local when `plans/*/tickets/` holds tickets, else GitHub when a remote points there (tickets sit beside the code, and parallel workers need it), else local.

For GitHub:

- **Repo.** `gh repo view --json nameWithOwner,isFork`. If it fails, say what is missing (no GitHub remote, or `gh` not signed in) and stop; leave the remotes alone. In a fork, or a repo that isn't the user's, confirm which one gets the labels and pass `--repo <owner/name>` to every `gh label` command.
- **Labels.** Ask "Keep the default label names?", recommending yes; with an existing doc, show its names and ask about those. On a no, show all roles at once, each with the closest existing label or else the default, and take the changes in one reply.
- **Issue types.** `gh api repos/<o>/<r>/issue-types --jq '.[].name'`. Fill "Type in this repo" with the type of that name or the closest one (`Defect` for Bug; ask when unclear) and set `Issue types: yes`. If the call fails or lists nothing: `Issue types: no`, table at its defaults.
- **Land command.** If the repo has a script that lands a PR (`deploy/land.sh`, `scripts/land*`), ask whether workers should finish with it, and find its command that reports progress for Land status command. Otherwise both stay blank.

## Write

Show the doc, as a diff when one exists, and the labels to create, in the list the user confirms.

Create each label the repo lacks: `gh label create "<name>" --description "<meaning>"`, with the Meaning cell minus its "(read by)" part, because GitHub caps descriptions at 100 characters. Check against `gh label list --json name --limit 1000`, ignoring case: to GitHub `In-Progress` and `in-progress` are one label. "Already exists" is success. Existing labels stay as they are: no `--force`, no `gh label edit`.

## Repair checks

- It has every `##` section of its template and, on GitHub, a row for every role in the Labels table.
- It mentions none of `needs-triage`, `needs-info`, `wontfix`, `.scratch/`, `wayfinder` or `## Wayfinding operations`. Fix: rewrite it from the template of the tracker it describes, without those lines. Ticket files and GitHub labels stay; `.scratch/` tickets move to `plans/` only if the user asks.
- On GitHub, every "Label in this repo" exists; create the missing ones.
- With `Issue types: yes`, every "Type in this repo" is in the `issue-types` list. Otherwise ask which type fills the role, or set `Issue types: no` when none fits.

Judge the labels and types against the rewritten doc.
