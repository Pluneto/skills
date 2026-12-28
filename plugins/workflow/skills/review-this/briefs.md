# Briefs

Fill the `<...>` fields and keep the lines for your target. Every field, in every round, goes in without secrets.

## Round 1

```
Review only. Read files and run read-only commands. Change nothing in the repo; try things in a scratch copy in a temp folder if you can. Start no sub-agents or other reviewers. Don't open, search or copy files that hold secrets, such as .env or key files, nor their Git history: <those here, or none>. Keep them out of every diff, and run code with made-up credentials only.
Read first, then run only what reading leaves in doubt, not the checks below that passed on this version: few commands, each under a minute.

Repo: <$repo, as in reviewer.md>   Base: <sha>   Paths: <paths>   Plan: <path>
Intent: <1-2 sentences; for a plan, the user's request word for word>
Out of scope: <1 sentence>
Checks run: <each command and result, already-failing ones named>

[Code] Read the callers too. Find bugs, broken callers, and requirements of the plan that are missing or wrong. Go through the request sentence by sentence and try the doubtful ones by running the code, old data and refused input included. A missing test is a finding only where a later break would be costly. Code the intent doesn't need is a nit with "Fix: remove".

[Plan] You did not write this plan. Find what would make the build fail or deliver the wrong thing: something the goal needs that no milestone covers, claims about the project or its tools that are false (check them against the code), parts that contradict each other or leave two builders guessing, a "Done when" that is vague or misses promised behaviour, a hard-to-undo step without a safeguard, something only the user can supply that isn't listed. Challenge a user decision only when it rests on a false fact, and start that claim with "needs decision:". The goal is the scope.

Severity: blocker = the intended case is wrong, or the build would fail. should = a real problem within the intent. nit = everything else.

Reply with only this, one line per finding, ids kept for later rounds:
VERDICT: APPROVE | CHANGES
S<n> [blocker|should|nit] <file:line, or plan section> <claim>. Fix: <smallest fix>
APPROVE means no blocker or should remains.

<the diff and each untracked file in full, or the plan text>
```

## Later rounds

```
Round <n>. Same rules and reply format. Check only the open ids and what changed.
Ledger:
fixed: S<n> - <what changed>
disagree: S<n> - <evidence>
declined: S<n> - <reason>

Mark each earlier id "S<n> resolved" or "S<n> still open: <reason>", then list new findings under new ids.

<diff -u of the last and current version>
```
