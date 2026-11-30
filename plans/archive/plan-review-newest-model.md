# Plan: review-this always uses the newest reviewer model at medium effort

Created 2026-11-30 with /plan-this. Attach this file to a Claude chat and run /build-this (or say "build this plan") to continue.

## Goal

**Request (user's words):** "update the plan-this skill to use the latest Sol model on medium effort for reviewing, consider just using the review-this skill." Then, on the deepened goal: "Also make sure it picks the latest opus model as well, fix it in review-this once."

**Accepted goal:** Every `review-this` run uses the other provider's newest model at effort `medium`. From Claude, that is the newest Sol model, looked up at run time from the Codex CLI's model list. From Codex it is the newest Opus through the `opus` alias, and Claude Code's sub-agent fallback runs Opus too; the fallback on a Codex host stays as reviewer.md describes it today. `plugins/workflow/skills/review-this/reviewer.md` states the model and effort once, in its "Pick the reviewer" section, and its command templates take `<model>` and `<effort>` from there instead of hard-coding them. `plan-this` keeps delegating its plan review to `review-this` and names no model itself; `build-this`'s reviews get the same default. The workflow plugin is bumped 2.3.1 -> 2.3.2.

**Why:** `plan-this` already reviews only through `review-this`. Commit ba78f2a changed reviewer.md's Pick line to `gpt-6.2-sol` / `medium` but left the Codex commands at `-m gpt-6.1-sol` with `model_reasoning_effort="high"` and the Claude commands at `--effort high`. Agents copying the commands still run 6.1-sol at high: the latest Codex session file on this box records `"model":"gpt-6.1-sol"`, `"effort":"high"`, while plans/plan-thread-pin.md reports a run at 6.2-sol medium, so runs differ.

**Constraints:**
- Fix it in review-this once; plan-this names no model or effort.
- KISS: no new script, helper or config file; the lookup is one shell pipeline written in reviewer.md.
- `plugins/workflow` names no host (scripts/validate HOST_TERMS).
- Repo release rules (README "Changing a skill"): `scripts/bump workflow`, `scripts/build-marketplace`, `scripts/validate`; the pre-commit hook runs them.
- Box rules: one branch, one PR; Pluneto repo, so merge only on an explicit "merge if".

**Skills used while planning:** none. considered skill-tools:skill-updater and skill-tools:writing-for-agents, skipped: both apply to writing the edit (build phase); considered engineering:codebase-design, skipped: no module interface to design.

**Plan review:** review-this, plan target, by Codex CLI with `gpt-6.2-sol` at medium effort, 3 rounds. It ended at the budget, not with an approval. Rounds 1 and 2 raised S1–S5 and all were fixed, confirmed resolved in round 3:
- S1: the Opus fallback is limited to Claude Code.
- S2: the lookup is bounded with `timeout 30` and `pipefail`, and its online refresh is stated.
- S3: resume rounds reuse round 1's model.
- S4: the smoke test loads the worktree plugin.
- S5: positive template checks and an Opus end-to-end check from Codex.

Round 3 raised S6 and S7, fixed afterwards and not re-reviewed:
- S6: `--skip-git-repo-check` on the Codex smoke test.
- S7: the smoke test uses workspace-write with network on and only Claude's config folder writable, not full access.

Nothing declined; nothing needed a user decision.

## How we'll know it worked

- No hard-coded value left: `rg -n 'gpt-6|claude-opus|--effort (low|high|xhigh|max)|reasoning_effort="(low|high|xhigh|max)"' plugins/workflow/skills/review-this/reviewer.md` prints nothing.
- Every template takes both values: each of the four command lines (Codex start and resume, Claude start and resume) contains `<model>` and `<effort>` (`rg -c '(-m|--model) <model>' ...` = 4 and `rg -c '(model_reasoning_effort="<effort>"|--effort <effort>)' ...` = 4). The resume lines say they reuse the saved `$dir/model` values.
- `scripts/validate` and `scripts/build-marketplace --check` pass.
- Sol path, run for real from Claude with the edited worktree (`claude -p --plugin-dir <worktree>/plugins/workflow --output-format stream-json --verbose` running `/workflow:review-this` on a 10-line throwaway plan in a `mktemp -d` folder). Its tool calls show it read the worktree's reviewer.md, not the plugin cache's. Codex's own session file for that run (`~/.codex/sessions/**/*<session id>*.jsonl`) records `"model":"<lookup output>"` and `"effort":"medium"`, and the report's **Review:** line says the same.
- Opus path, end to end from Codex: `codex exec --skip-git-repo-check -s workspace-write -c sandbox_workspace_write.network_access=true -c 'sandbox_workspace_write.writable_roots=["<Claude CLI config dir>"]' -C <mktemp -d folder with the throwaway plan>` is told (the nested `claude` needs the network and write access to its own config folder; nothing else outside the scratch folder becomes writable) to follow `<worktree>/plugins/workflow/skills/review-this/SKILL.md` on that plan. The `command_execution` items in its `--json` output show a `claude -p` call with `--model opus --effort medium`, and that call's reply has a `VERDICT:` line.
- Opus alias: the Claude start template's flags run once with `--output-format json` on a one-line prompt, and `modelUsage` names the newest Opus (`claude-opus-5-5` today).

## Decisions

| # | Decision | Choice | Why |
|---|---|---|---|
| 1 | Where the fix lives | review-this's reviewer.md only; plan-this unchanged | plan-this already delegates; one place to keep current (user) |
| 2 | Which models | Newest on both sides: newest Sol from Claude, newest Opus from Codex and in Claude Code's sub-agent fallback | user |
| 3 | How "newest Sol" is found | At run time: `model=$(set -o pipefail; timeout 30 codex debug models \| jq -r '.models[].slug' \| grep -E '^gpt-[0-9.]+-sol$' \| sort -V \| tail -1)`, used only when it exits 0 and `$model` is not empty (returns `gpt-6.2-sol` today in 0.06 s; by default it refreshes the catalog, `--bundled` would skip that). Saved to `$dir/model` with the effort, and every later round's resume uses those saved values, including a model a retry switched to | Survives Sol releases without a skill edit; no pinned name to go stale |
| 4 | How "newest Opus" is found | `claude --model opus` (the CLI's alias for the latest Opus; `claude -p --model opus --output-format json` reports `modelUsage` `claude-opus-5-5` today); Agent tool model `opus` for Claude Code's fallback | Documented alias in `claude --help`; nothing to look up |
| 5 | Effort | `medium` on every path (Codex, Claude CLI, sub-agent fallback) | user; accepted default for the fallback |
| 6 | Lookup returns nothing, fails or times out | A non-zero exit (pipefail catches a failing stage, even with partial output) or an empty result: treat it as a failed run: the existing sub-agent fallback, with the reason on the report's Fallback line | No new rule, no stale backup name (user) |
| 7 | Proof of the model actually run | Codex's own session file, plus the report's Review line | Evidence from the CLI, not the author (accepted default) |

Accepted defaults: the fallback sub-agent runs at effort medium (was high); Done when uses Codex's session file; KISS as a standing constraint; the existing rule "when the account isn't served the default model, run again with the newest model the error or CLI names" stays; the report keeps naming the model as actually run (for the Claude CLI that is `opus`, since text mode reports no resolved model name).

## Needs from you

- *can wait*: "merge if <X>" for the PR (Pluneto/skills is a Pluneto repo). Meanwhile the PR stays open and is reported.

## Steps

### M1: review-this picks the newest model at medium, stated once

**Outcome:** reviewer.md's Pick section says how to get the newest Sol (the lookup pipeline, with `timeout 30`) and the newest Opus (`opus`), at effort `medium`. It also says an empty lookup is a failed run, and that the model and effort round 1 ran with are saved to `$dir/model` for later rounds. Every Codex and Claude command template uses `-m <model>` / `--model <model>` and `model_reasoning_effort="<effort>"` / `--effort <effort>`. Claude Code's sub-agent fallback runs model Opus at effort medium. Workflow is bumped to 2.3.2 and the marketplace regenerated.

- [x] Edit `plugins/workflow/skills/review-this/reviewer.md`: the Pick section, the four command blocks, and the Claude Code fallback bullet. Leave `SKILL.md` and `briefs.md` alone; they name no model or effort.
- [x] `scripts/bump workflow`, `scripts/build-marketplace`, `scripts/validate`.
- [x] Sol smoke test with `--plugin-dir` (see How we'll know), then read Codex's session file for its session id. Then run the Opus end-to-end check from Codex and the alias check.
- [x] Branch, commit, push, PR (pr skill for the body), watch CI.

**Done when:** every check under "How we'll know it worked" passes, and PR CI (`validate.yml`) is `success` on the PR's head commit.

**Skills:** skill-tools:skill-updater - Need: an edit to an existing marketplace skill in its source clone; Provides: keep frontmatter and name, edit in the source repo not the plugin cache, bump + validate before commit; Without it: an edit in `~/.claude-pool/plugins/cache` that the next update overwrites. engineering:pr - Need: the PR body; Provides: the repo's body template; Without it: a body missing the sections the user expects.

## Risks and assumptions

- **`--plugin-dir` next to the installed workflow 2.3.1.** The smoke test might still load the installed copy. Mitigation: run the smoke test with `--output-format stream-json --verbose` and check that the tool calls read `<worktree>/plugins/workflow/skills/review-this/reviewer.md`, not a path under `plugins/cache`. If they read the cache, rerun with the installed workflow plugin disabled for that run.
- **`codex debug models` is a debug subcommand** and could change shape in a later CLI. Mitigation: an empty or failing lookup is a failed run that falls back to the Opus sub-agent, and the report's Fallback line says why, so a break is visible, not silent.
- **The catalog can list a Sol the account isn't served.** Mitigation: the existing "run again with the newest model the error or CLI names" rule.
- **`sort -V`** needs GNU or recent BSD sort. Assumed present on the hosts that run Codex (Linux box; macOS sort supports -V).
- **A non-Sol model with a "-sol" suffix pattern** (e.g. a future `gpt-7-sol-mini`) is excluded by the anchored regex; a renamed family would make the lookup empty, which falls back visibly.
- **Lower effort for build-this's code reviews** (high -> medium): intended by ba78f2a; accepted.

## Build log

- M1 review-this picks the newest model at medium (main agent): check pass. Details:
  - **Template checks:** the hard-coded `rg` printed nothing; `<model>` 4/4 and `<effort>` 4/4. `scripts/validate` ok, `build-marketplace --check` ok.
  - **Sol path:** `claude -p --plugin-dir <worktree>/plugins/workflow` read the worktree's reviewer.md, not the cache's. Its lookup returned `gpt-6.2-sol` and `$dir/model` held `gpt-6.2-sol medium`. Codex's session file `~/.codex-pool/sessions/2026/11/30/rollout-…-01a22cee-….jsonl` records `"model":"gpt-6.2-sol"` and `"effort":"medium"`; the run approved in 2 rounds.
  - **Opus path:** `codex exec` with workspace-write, network on and only `$CLAUDE_CONFIG_DIR` writable followed the worktree's review-this. It ran `claude -p --model opus --effort medium …`, and its report says "Claude CLI, `opus` at `medium`, 1 round - approved". The alias check's `modelUsage` showed `claude-opus-5-5`.
  - **Deviations:**
    - Codex keeps its sessions under `$CODEX_HOME`, which the box's `codex` wrapper sets to `~/.codex-pool`, not under `~/.codex/sessions` as the plan says. `~/.codex` stopped at 2026-11-07, so the plan's "latest Codex session file" evidence of 6.1-sol at high dates from then.
    - `scripts/build-marketplace` needs PyYAML, so I put it in a scratch venv.
    - review-changes was not run: the diff is 15 lines, and both live runs exercised the new text end to end.
  - **Owed:** "merge if" from the user (Pluneto repo).
  - **Skills:** skill-updater made sure the edit went into the source clone and that the bump and validate ran before the commit. The pr skill provided the PR body.
