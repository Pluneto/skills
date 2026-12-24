---
name: "option-debate"
description: "Generate, shortlist and debate options for a decision or planning step using parallel agents that argue; use when comparing alternatives or stress-testing a choice."
---

# Option debate

## When to use it

Any decision or research step where the best option is not obvious. Skip trivial choices.

## Setup

If the harness has agent teams and they are on (in Claude Code: `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` and an interactive session), use an agent team whose teammates can message each other. Otherwise run the same phases with parallel subagents, and do the debate in the lead by setting each option against the others.

Use at most four workers per step. Each gets the decision, its constraints and its own role in its spawn prompt, because it does not see this conversation.

## Phase 1: generate independently

One worker per lens, each working alone at first:

- **Existing solutions:** use web search.
- **Constraints first:** start from what must hold.
- **Analogies from other fields.**
- **Assumption breaking:** deliberately break one stated assumption, and name it.

Each worker writes three to five options, each with a one-line description and a reason it could work.

## Phase 2: shortlist

Merge duplicates, group similar options and keep three or four. At least one must not be in the obvious category.

## Phase 3: debate

One advocate per shortlisted option makes its strongest evidence-backed case. One skeptic looks for failure modes, hidden costs, and what every advocate misses. With four options the lead is the skeptic, which keeps the step at four workers.

Advocates and the skeptic challenge each other directly (with subagents, the lead does this as in Setup). Stop when positions converge or after three challenge rounds.

## Phase 4: decide

| Option | Main trade-offs | Key risks | Evidence per claim |
|---|---|---|---|

Then give one recommendation and what would change it.

## Working rules

- With a team, shut down each phase's teammates once their results are in.
- Run every lens and phase. Neither a caller nor cost trims them; if a decision is too small for that, don't debate it.
- Don't ask the user between phases unless a choice is irreversible and could reasonably go either way.
- Record the decision and the rejected options where the calling skill says.
- Keep the output to about one page.
- Verify every factual claim against a source before it enters the table.
