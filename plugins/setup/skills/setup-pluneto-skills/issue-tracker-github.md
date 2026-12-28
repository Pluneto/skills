# Issue tracker: GitHub

Tickets for this repo live as GitHub issues. Plans stay as files under `plans/`. Use the `gh` CLI for every operation; it infers the repo from `git remote -v`.

## Labels

Skills name a **role**; apply the label in the "Label in this repo" column.

| Role | Default label | Label in this repo | Meaning (read by) |
|---|---|---|---|
| agent | `ready-for-agent` | `ready-for-agent` | Fully specified; an agent can build it unattended (build-this, dispatch) |
| human | `ready-for-human` | `ready-for-human` | Needs the user: a console step, a decision, a physical action (build-this, dispatch) |
| claim | `in-progress` | `in-progress` | A worker holds this ticket (Claim, Release, dispatch's stale-claim list) |
| decision | `needs-decision` | `needs-decision` | A worker parked this ticket on a question only the user can answer (dispatch's workers) |
| draft | `draft` | `draft` | A rough note or idea, not yet planned. No agent builds, claims or dispatches it (plan-this, build-this, dispatch) |
| planned | `planned` | `planned` | plan-this planned it; it waits for build-this (plan-this, build-this) |
| high | `priority:high` | `priority:high` | Address immediately: worked first, listed first (build-this, dispatch) |
| low | `priority:low` | `priority:low` | Do whenever: worked last. No priority label means normal (build-this, dispatch) |

Every ticket carries exactly one of the agent and human labels.

## Issue types

Issue types: yes

Skills name a **role**; set the type in the "Type in this repo" column. With `Issue types: no`, or a role missing from the table, skip the type.

| Role | Default type | Type in this repo |
|---|---|---|
| bug | `Bug` | `Bug` |
| feature | `Feature` | `Feature` |
| task | `Task` | `Task` |

Which type an issue gets: a ticket is a bug when it fixes wrong behaviour, a feature when it adds behaviour, else a task. Dispatch's Batch issue: task. `Main is red`: bug, plus the high label.

## Conventions

- **Target repo**: before the first `gh issue create` of a session, run `gh repo view --json nameWithOwner`. In a fork, `gh` can default to the upstream parent; when the name is not the user's repo, confirm with the user before creating anything.
- **Create an issue**: `gh issue create --title "..." --body "..." --label "<label>"`, with a heredoc for multi-line bodies.
- **Type**: add `--type "<type>"` to `gh issue create` only when `Issue types: yes` and the role is in the table; `gh issue edit <n> --type` changes it. `gh issue list --type` filters.
- **Milestone**: milestones are the user's (releases, time boxes). Keep any milestone on an issue you edit; a ticket inherits its source issue's (`--milestone "<name>"`). build-this and dispatch accept `milestone "<name>"` as the ticket set (`gh issue list --milestone "<name>"`).
- **Priority**: high first, then normal (no label), then low last, within blocker order. Tickets inherit the source issue's priority label. Only `Main is red` gets the high label from an agent; the user sets the rest.
- **Read an issue**: `gh issue view <n> --json number,title,body,labels,comments`.
- **List issues**: `gh issue list --state open --json number,title,labels` with `--label` and `--state` filters.
- **Sub-issue of a parent**: `gh issue create --parent <parent> ...`, or `gh issue edit <parent> --add-sub-issue <child>` (gh 2.94+). Without sub-issues, put `Part of #<parent>` at the top of the child body.
- **Blocking**: GitHub's native issue dependencies. `gh issue create --blocked-by <n>,<n> ...` or `gh issue edit <child> --add-blocked-by <blocker>` (gh 2.94+). Older gh: `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`, where the database id comes from `gh api repos/<owner>/<repo>/issues/<n> --jq .id` (not the `#number`). Where dependencies aren't available, a `Blocked by: #<n>, #<n>` line at the top of the body. A ticket is unblocked when every blocker is closed.
- **Count open blockers**: `gh api repos/<owner>/<repo>/issues/<n> --jq .issue_dependencies_summary.blocked_by` (0 means startable). `gh issue view <n> --json blockedBy` also lists closed blockers; filter it with `--jq '[.blockedBy.nodes[] | select(.state == "OPEN")] | length'`.
- **Comment**: `gh issue comment <n> --body "..."`.
- **Labels**: `gh issue edit <n> --add-label "..."` / `--remove-label "..."`.
- **Close**: `gh issue comment <n> --body "..."`, then `gh issue close <n>` (on an already-closed issue, `gh issue close --comment` drops the comment and still exits 0).

## Drafts

When the user says "note this idea" (or "jot this down"): file an issue with the draft label, a type (task unless it is plainly a bug or a feature), and any priority they name. Nothing more.

Flow: `draft` → `/plan-this issues <n…>` → `planned` → `/build-this <n>`. Agents never build, claim or dispatch a `draft` issue; point to `/plan-this issues <n>` instead.

## Claim

One way to hold a ticket, used by every skill and worker. Labels have no compare-and-set, so the **claim comment** decides, not the label: the earliest `claimed by` comment since the last `released:` comment wins. Only comments from the owner, members and collaborators count, so outsiders on a public repo can neither claim nor release.

**Winner command** (prints the winning claim's URL, or an empty line when the ticket is free):

```sh
gh issue view <n> --json comments --jq 'reduce (.comments[]
    | select(.authorAssociation | IN("OWNER","MEMBER","COLLABORATOR"))) as $c (null;
  if ($c.body | startswith("released:")) then null
  elif . == null and ($c.body | startswith("claimed by ")) then $c.url
  else . end)'
```

1. **Check it is free**: `gh issue view <n> --json state` says `OPEN` and the winner command prints an empty line. Otherwise stop: someone else holds it.
2. **Claim**: `gh issue comment <n> --body "claimed by <branch>"`, and note the comment URL it prints (your claim's identity, since two claims can have the same text); then `gh issue edit <n> --add-label "<claim label>"`. The comment goes first, so a crash in between leaves a claim that Release can clear, not a bare label.
3. **Confirm**: wait 10 s (a rival's comment can take a moment to show), then run the winner command. Done when it prints your claim's URL: you hold the ticket. Any other URL means you lost: stop, change nothing, leave the label (the winner holds it), and report the winning comment.

## Release

Every claim ends with a `released:` comment, so a reopened issue is free again.

- **Done**: the PR body says `Fixes #<n>`, so merging closes the issue. Then `gh issue comment <n> --body "released: done in #<pr>"` and `gh issue edit <n> --remove-label "<claim label>"`.
- **Abandoned or stale** (the worker stopped, or dispatch lists the claim as stale): `gh issue comment <n> --body "released: <reason>"`, then `gh issue edit <n> --remove-label "<claim label>"`.

## Parallel work

Read by a parallel-worker skill (dispatch in the `t3code` plugin) and by the workers it briefs. A blank field uses the fallback in brackets.

- **Max workers**: 5
- **Land command**: [blank: push the branch, open the PR with `Fixes #<n>`, watch CI, merge per the repo owner's rule]
- **Land status command**: [blank: `gh pr checks <pr>`, re-run every few minutes until no check is pending; "no checks reported" is green only in a repo without CI workflows; otherwise the checks have not started yet]
- **Areas map**: `docs/agents/areas.md` [missing: dispatch infers areas from the issues and `git log --name-only`]
- **Verify command**: [blank: the check commands are the verification]. What a worker runs before opening its PR to prove the change, and the command that reports its result, for example a land script's dry run and its status command.
- **Review command, Codex reviewer** (optional helper): [blank: the worker gets its review from a different model another way, such as a sub-agent or a child agent on another model; every dispatched PR needs a passing review before it merges]. `<dir>` holds `input.md` (instructions, issue, diff) and gets `review.md`; the worker fills `<dir>`, `<model>` and `<effort>`. For example: `codex exec --ephemeral --skip-git-repo-check -s read-only -C <dir> -m <model> -c 'model_reasoning_effort="<effort>"' -o <dir>/review.md - < <dir>/input.md`
- **Review command, Claude reviewer** (optional helper): [blank: as above]. For example: `cd <dir> && claude -p --model <model> --effort <effort> --tools "" --no-session-persistence < input.md > review.md`
- **Main health command**: prints `green`, `pending` or `red <run url>` for the default branch's head commit; workers without a Land command check it before merging, and dispatch's orchestrator watches main with it. [blank: dispatch's main-health.md]
- **Decision owner**: [blank: the repo owner's login]. The GitHub login a parked worker mentions (`@<login>`) so the person who makes product calls gets the notification; set it when a machine account owns the repo.

## When a skill says "publish to the issue tracker"

Create a GitHub issue. A ticket gets the agent or human label and a type as in **Issue types**.

## When a skill says "fetch the relevant ticket"

Read it as in **Read an issue**.
