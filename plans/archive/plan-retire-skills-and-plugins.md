# Plan: retire four workflow skills and the pin and cli-host plugins

*Created 2026-12-23 with /plan-this. Attach this file to a Claude chat and run /build-this (or say "build this plan") to continue.*

## Goal

**Request:** "archive to-questionnaire, handoff, to-tickets, wayfinder from Workflow. delete pin and cli-host because those aren't being used anymore since I have claude-keel, but confirm that first."

**Accepted goal:** Move `to-questionnaire`, `handoff`, `to-tickets` and `wayfinder` from the `workflow` plugin into `archive/`, following `archive/README.md`. Delete the `pin` and `cli-host` plugins. Clean up every live pointer to any of the six: other skills, the setup skill, tracker docs, README, CLAUDE.md, marketplace and check scripts, including the code in t3code's compaction hook that only `cli-host` used. Keep old plans and history docs. Bump the version of each changed plugin and finish with `scripts/validate` passing.

**Confirmed:** `pin` and `cli-host` are not enabled or installed on this machine (WSL `~/.claude`, Windows `.claude`), no reference was found in Codex's files, and keel 1.2.0 has its own `#pin` hook and compaction helper (with tmux typing). Not checked: other machines and other people using the public marketplace.

**Constraints:** smallest change that does it; no new features.

**Skills used while planning:** none.

**Plan review:** plan by Codex CLI, gpt-6.2-sol at medium, 3 rounds, approved. Fixed: a test mixing removed and kept behaviour is split; marketplace and skill-count checks read the files directly; label deletion is its own milestone, targets `Pluneto/skills`, deletes only after successful empty usage checks and verifies with a paginated list. Nothing declined.

## How we'll know it worked

- `scripts/validate` exits 0, locally and in the PR's CI.
- This search prints only intended lines (archive restore notes, the README licence credit), each one looked at:
  `git grep -nIiE 'to-questionnaire|/handoff|to-tickets|wayfinder|cli-host|--host|plugins/pin|pin@' -- . ':!archive' ':!plans' ':!docs/baseline.md' ':!docs/merge-map.md' ':!docs/merge-review.md'`
  Plus a read of `git grep -nwi 'pin\|handoff'` hits, since the bare words also have ordinary meanings.
- `jq -r '.plugins[].name' .claude-plugin/marketplace.json` prints neither `pin` nor `cli-host`, and `jq '.skills|length' plugins/workflow/.claude-plugin/plugin.json` prints 8.

## Decisions

| # | Decision | Choice | Why |
|---|---|---|---|
| 1 | Multi-session work without to-tickets | Point to `build-this` (saved plan or planned issue). Tickets the user writes still work with `build-this` and `dispatch` | Simplest; nothing splits a plan into tickets any more, accepted |
| 2 | wayfinder traces | Remove from tracker docs and setup templates, and delete the five `wayfinder:*` GitHub labels | No issue, open or closed, has any of them |
| 3 | Delivery | Branch and pull request; the user merges | Review and CI before installed copies update |
| 4 | Defaults | As below | Accepted |

**Accepted defaults:** archived skills get `metadata.internal: true` and a row each in `archive/README.md`; `which-skill` says "ask for a summary file" instead of `/handoff`; versions workflow 3.0.0, t3code minor, setup patch; apart from the GitHub labels nothing outside the repo is touched.

## Needs from you

- *Can wait:* merge the PR. The labels are deleted after the merge.

## Steps

### M1: the six are gone and nothing points to them (one PR, ready to merge)  ✔

- [x] `git mv` the four skill folders (with LICENSE and agents/) to `archive/`; add `metadata.internal: true`; add four rows to `archive/README.md` (the wayfinder row says restoring also needs its tracker-doc sections and labels).
- [x] `git rm -r plugins/pin plugins/cli-host`.
- [x] `t3code` hook: remove the cli host from `hooks/compact_context.py` (tmux typing, `~/.claude/live-state` fallback, `--host`), the `--host t3` argument from `hooks.json`, and the cli tests from `test_compact_context.py`. T3 behaviour must not change: keep the t3 tests (including the no-typing case in `AutoCompactTests`, if it survives only as a cli-class test, move it) apart from dropping the argument; split `test_without_thread_id_is_silent_on_t3_and_nudges_on_cli` so its T3 silence assertion stays and its cli assertion goes. Check `evals/compaction_replay.py` and its test still pass.
- [x] `scripts/validate`: drop the four names from `VENDORED`, `pin` hooks from `UNIT_TESTS`, the `no-tracker-doc.md` and `compact_context.py` groups from `PAIRED`, and fix the docstring.
- [x] Workflow skills: `which-skill/SKILL.md` and `PHASE-BOUNDARIES.md`, `plan-this` (lines on to-tickets and wayfinder maps, including the draft-issues flow), `interview` (caller list), `build-this/tickets.md` and `no-tracker-doc.md`.
- [x] Tracker docs: `docs/agents/issue-tracker.md` and setup's `issue-tracker-github.md` / `issue-tracker-local.md`: remove wayfinder labels and "Wayfinding operations"; reword to-tickets mentions; draft flow becomes `draft` -> `/plan-this issues` -> `planned` -> `/build-this`.
- [x] `setup-pluneto-skills/SKILL.md`: the plugin list, the `workflow:handoff` example (use another user-invoked skill), repair check 14.
- [x] `README.md` (intro, plugin table, main flow, Scripts, licence line), `CLAUDE.md` workflow list, `workflow` plugin.json description.
- [x] `scripts/bump workflow major`, `scripts/bump t3code minor`, `scripts/bump setup`; `scripts/build-marketplace`.
**Done when:** all checks under "How we'll know it worked" hold and the PR's CI is green.

**Skills:**
- `skill-tools:writing-for-agents` - Need: rewording agent-read skills and tracker docs after removing four skills; Provides: its pruning and single-source checks (delete whole stale sentences, state the positive route); Without it: leftover "no longer use X" wording or half-deleted lines that send an agent to a missing command.
- `engineering:pr` - Need: a PR that deletes two plugins and four commands from a public marketplace; Provides: the Merge Danger section (door and blast radius); Without it: the PR omits what breaks for existing installs.

### M2: the wayfinder labels are gone (after the user merges)  ✔

- [x] For each of `wayfinder:map|research|prototype|interview|task`, re-check `gh issue list -R Pluneto/skills --state all --label <label>` and `gh pr list -R Pluneto/skills --state all --label <label>` both succeed and return nothing, then `gh label delete <label> -R Pluneto/skills --yes`. A label whose check fails or finds a match is left, and the milestone is reported blocked.

**Done when:** `gh api --paginate repos/Pluneto/skills/labels --jq '.[].name'` succeeds and prints no `wayfinder:` name.

**Skills:** none fit.

## Risks and assumptions

- **Public users of `pin`, `cli-host` or the four skills lose them on update.** Mitigation: major bump for workflow and the PR's Merge Danger note. Anyone who installed pin or cli-host must move to keel.
- **A planned issue can no longer reach `dispatch`** without hand-written tickets. Accepted (decision 1).
- **Removing cli code could change T3 behaviour.** Mitigation: the existing t3 tests stay and must pass.
- **Assumption:** no other machine of the user's runs `pin` or `cli-host`.

## Build log

- M1 the six are gone (main session): check pass - `scripts/validate` ok (8 targets), t3 hook and replay tests pass, search shows only the README licence line, 8 workflow skills; deviations: the cli-only no-typing test was removed with the typing code, review leftovers fixed (dead file checks, unreachable tracker question, stale handoff-file sentence); owed: user merges the PR; skills: writing-for-agents: stale lines cut whole, pr: Merge Danger section
- M2 the wayfinder labels are gone (main session): check pass - no wayfinder: name in the paginated label list; deviations: none; owed: none; skills: none
