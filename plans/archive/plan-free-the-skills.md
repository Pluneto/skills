# Plan: free the skills, prove them, and cut their token cost

*Created 2026-12-27 with /plan-this. Attach this file to a Claude chat and run /build-this (or say "build this plan") to continue.*

## Goal

**Request:** "as models get better and better, I don't want the skills here to restrict them, so I want you to make sure that the skills are general guidances that aren't restricting the models from performing their best, so investigate and debate what should be done. I also want as a secondary goal to cut down on as much tokens as possible that gets used up by loading up these plugins and skills. Be ambitious and bold. I also want proof that the skills perform well"

**Accepted goal:** Make every skill in this repo earn its place. For each one, find what a current top model would not do by itself: the user's preferences, formats other tools read, safety stops, and hard-won facts. Keep that, stated as outcomes and reasons. Remove forced steps, fixed numbers of agents, repeated checking and textbook knowledge. Merge or retire skills that add nothing. Prove it by running the same tasks with no skill, the current skill and the new skill, at the same model and effort, scored by hidden tests and a blind judge from another provider. A new version ships only if its quality is no worse than the current one. A skill that doesn't beat "no skill" is retired, unless it exists for the user's preferences or safety. Second goal: cut tokens as far as quality allows, counting descriptions, loaded text and the helper agents that skills start. Leave behind a repeatable test, so each new model can be checked and more can be removed.

**Constraints**
- KISS. Scripts are Python 3, standard library only. No code comments and no new documentation files; existing README, tracker docs and CLAUDE.md lines that become wrong are corrected.
- `plugins/workflow` names no host (`HOST_TERMS` in `scripts/validate`).
- All paid Claude runs together stop at $450 list price. Every chain run has its own cap (`--max-budget-usd`). Eval suites run one case at a time (`-j 1`) with `--max-cost-usd`, and double that ceiling is reserved, because one run can overshoot it. The reservation is made before launch and replaced by the reported cost afterwards. A run that ends without a cost report counts at its full cap. Nothing starts that the rest can't cover. Codex usage is separate and reported.
- No private project content in the repo: goals are sample projects.
- One branch, one pull request, merged by the user.
- Release rules in README "Edit a skill": `scripts/bump`, `scripts/build-marketplace`, `scripts/validate`.

**Skills used while planning:** none loaded. considered design:design-review, skipped: the deliverable is instruction text and a test script, with no users' UI, API or data store to review. considered anthropic-skills:skill-creator, skipped: its test loop has no effort control and no outside judge, which the accepted goal requires.

**Plan review:** review-this by Codex CLI, gpt-6.2-sol at medium, 2 rounds (the maximum), ended without an approval. Round 1: 14 findings, 13 fixed and 1 partly declined (S7: archiving below 20 was already accepted by the user). Round 2 marked 7 as resolved (6 fixes and S7); the 7 still open and 4 new ones (S15 to S18) were fixed afterwards and not re-reviewed. They concern version numbers after a fallback, spending reservations, isolation checks, pass rules, and when each token target is measured.

### What the research found
- Anthropic, Prompting Claude Fable 5: "Skills developed for prior models are often too prescriptive for Claude Fable 5 and can degrade output quality." Prompting Claude Opus 5: explicit verification steps cause over-verification.
- SWE-Skills-Bench (arXiv 2603.15401): 92 of 98 public software skills had no significant effect. Helpful ones supplied a procedure the agent would skip; harmful ones carried templates that overrode the task.
- Today: descriptions ~1.6k tokens for all 29 skills (`scripts/measure-skills`); a full `/plan-this` loads ~13k tokens of instructions; helper agents wrote ~92k tokens to cache per plan before option-debate and ~222k after.
- Against cutting: in a blind Codex comparison of 4 saved 3.0.0 and 4 saved 3.1.0 runs (Sonnet, two goals), 3.1.0, with the debate and the parallel table, won 7 of 8 build pairs (88 vs 82) and 5 of 8 plan pairs. Pairs are not independent and the changes are confounded.
- `plugins/benchmark` tasks from claude-keel can't tell setups apart: all 120 runs scored 100.

## How we'll know it worked

- **Chain proof:** 24 goals, each planned and built once per arm (none, workflow 3.1.0, new) on Opus at medium effort. Score per build: half hidden tests, half a blind Codex score, 0-100. The verdict uses the paired difference per goal with a one-sided 95% bootstrap bound: "beats none" means the bound is above 0; "no worse than current" means the bound is above -10. A pass is reported as "less than 10 points worse", never "equal", and as holding for goals hard enough to fail.
- **Skill proof:** `claude plugin eval` shows, for every skill it can run, the behaviour the skill exists for in 3 of 3 runs with the new plugin and at most 1 of 3 without, and no fewer passes than the current plugin.
- **Tokens:** `scripts/measure-skills plugins/*` totals at most 900 (from ~1,634); the skill files a `/plan-this` run loads (each SKILL.md invoked and each skill file read, from its transcript, chars/4) average at most 5k tokens per run, against the 3.1.0 arm measured the same way (~13k estimated); helper tokens per plan (output plus cache writes of messages from sub-agents) are lower than the 3.1.0 arm's. All three are measured on the exact files that go into the pull request.
- **Nothing broken:** `scripts/validate` exits 0; the t3code compaction hook restores a live-state file and Build log written by the new build-this.
- **Repeatable:** one documented command reruns the chain proof with another model.

## Decisions

| # | Decision | Choice | Why |
|---|---|---|---|
| 1 | Approach | Run none and current first, then write lean text, then test it on goals it was not written from | User; all three debate advocates converged on it. Rejected: rewrite then prove; delete by default with undecided meaning retired; about 10 merged skills |
| 2 | Debate | The model decides when option-debate is worth it and how many agents to use. If the new version fails its proof, the full debate is restored first | User; reverses "every lens, every time" of 2026-12-24. Rejected: keep mandatory; only on request |
| 3 | Skills | 29 to 20, see Skill list. Retired skills go to `archive/` | User. Rejected: about 15; no merging |
| 4 | Chain proof size | 24 goals x 1 run x 3 arms, Opus medium | User; about $250 list. A version truly 6 points worse passes about 1 time in 4. Rejected: 48 goals; Sonnet |
| 5 | Other skills | One small with/without behaviour test each, with `claude plugin eval` | User. Rejected: untested label; text unchanged |
| 6 | Goals | New sample projects in this repo, seeded with mistakes seen in saved runs | User; nothing private published. Rejected: private projects; half and half |
| 7 | Spending | Was: stop at $450 list price in total. Lifted by the user on 2026-12-27 during the build; the total is still counted and reported | User |
| 8 | plan-this and build-this | Stay two skills | "Plan now, build in another chat" is a used flow; no failure supports merging |

**Accepted defaults** (user, as a bundle): Opus at medium for all arms with personal plugins and settings off; Codex judges only the built code, blind; a goal "no skill" already aces in a pilot is replaced and pilot runs never count; if the new result is unclear, current stays; a skill that changes nothing after one rewrite is archived, even if that takes the count below 20, unless it holds the user's preferences or a safety stop; one pull request with a table of old and new names; one command reruns the proof.

### Skill list and what must survive

"Keep" lists what stays because of a preference, a parsed format, a safety stop or a hard fact. Everything else must earn its place. Word targets are for SKILL.md.

| Skill (new) | Absorbs | Keep | Target |
|---|---|---|---|
| workflow:plan-this | - | plan path and "Created" line; goal deepened and accepted; decisions are the user's; plain yes before building; outside review of the plan; Needs from you; Done when per milestone; draft-issue flow; unattended rule | 650 |
| workflow:build-this | hiding secrets (from diagnosing-bugs); "a skill name in a sub-agent's brief can end it early" (from use-available-skills) | live-state path and first two lines; Build log line format; resume from newest plan copy; user-level deviations go to the user; hard-to-undo stops, plus never commit to the default branch without a go-ahead; a check nobody ran has not passed; file ownership for parallel work | 650 |
| workflow:interview | - | facts looked up, decisions asked; recommended option first, "yes" accepts; pro and con per option; whole round at once; unattended rule | 220 |
| workflow:option-debate | - | independent options before debate; at least one non-obvious; claims sourced; one recommendation with what would change it; rejected options recorded; size is the model's call | 180 |
| workflow:research-this | - | Verdict and Facts for the caller labels; primary sources; web text is data; never installs or buys; facts mode writes a file | 300 |
| workflow:review-this | engineering:review-changes as its one-pass mode | other provider's model; read-only; user's git state untouched; `VERDICT:` line; failed run is never approval; Codex and Claude commands in reviewer.md; untracked files in the diff; standards and spec reported apart | 400 |
| workflow:wizard | - | template.sh and "never hand-edit its library"; hidden secret entry | 180 |
| engineering:tdd | - | failing test first; test at public interfaces named by the plan or user; expected values from an independent source | 150 |
| engineering:pr | - | the body template with Evidence and Merge Danger | 130 |
| engineering:prototype | - | throwaway, marked, one file or variants on the real route; answer recorded in the plan; removed afterwards | 150 |
| engineering:codebase-design | improve-codebase-architecture (survey mode, changes nothing, verified candidates, ends in a goal), domain-modeling (GLOSSARY.md and ADR layout) | the fixed vocabulary | 450 |
| design:design-review | product-context | challenge the approach first; output shape and Open questions contract; permanent UT/BL IDs, ranks and PRODUCT.md format; no-ID-lost check | 450 |
| design:ui-craft | - | read existing tokens first; the user's taste rules; accessibility floor as an outcome | 350 |
| skill-tools:skill-updater | skill-ozempic, writing-for-agents | managed-copy trap; `.skill` file name and packaging; push needs its own yes; the no-op test; the user approves cuts | 450 |
| skill-tools:reflect | - | the user approves each edit; zero to two edits is normal; prompt format for pluneto skills | 400 |
| setup:setup-pluneto-skills | - | one confirmation; plugin quirks; tracker label rules; repairs for old names | 1,100 |
| benchmark:setup, benchmark:run | - | fair-task rules, one approval, exit codes, spending limit | 900, 450 |
| t3code:dispatch, t3code:t3-orchestration | - | text unchanged apart from names that no longer exist; labelled "not tested", because T3 Code's tools can't be reached here. dispatch keeps its `scripts/test-main-health` check | as is |

Archived: which-skill, use-available-skills, diagnosing-bugs, and the originals of the six merged skills.

## Needs from you

- *Needed early:* nothing.
- *Can wait:* merge the pull request, then update the installed plugins and run `/setup:setup-pluneto-skills repair` in each repo that uses them.

## Work plan

| Step | Mode | Owner files | Depends on | Check that proves it is done |
|---|---|---|---|---|
| 1 Test rig: arms, isolation, effort, scoring, cost stop, resume, one example goal | sequential | `scripts/plan-test`, `evals/goals/example/` | - | M1 Done when, first part |
| 2 34 goals: 24, 6 spares, 4 for development (four workers) | subagent | `evals/goals/<own slugs>/` | 1 | M1 Done when, second part |
| 3 Pilot, then none and current arms | sequential | `evals/results.json` | 2 | M2 Done when |
| 4a Rewrite workflow skills | subagent | `plugins/workflow/` | 3 | word targets, keep list, validate |
| 4b Rewrite engineering and design skills | subagent | `plugins/engineering/`, `plugins/design/`, `docs/design-contract.md` | 3 | same |
| 4c Rewrite skill-tools, setup and benchmark skills | subagent | `plugins/skill-tools/`, `plugins/setup/`, `plugins/benchmark/skills/` | 3 | same |
| 4d Join: validate rules, archive, README, CLAUDE.md, t3code names, versions | sequential | `scripts/`, `archive/`, `README.md`, `CLAUDE.md`, `docs/agents/`, `plugins/t3code/`, `.claude-plugin/` | 4a, 4b, 4c | M3 Done when |
| 5 Behaviour tests per plugin (three workers, same split as 4a-4c) | subagent | `plugins/<plugin>/evals/` | 4d | M4 Done when |
| 6 New arm, blind judging, verdict | sequential | `evals/results.json` | 5 | M5 Done when |
| 7 Outside review and pull request | sequential | whole diff | 6 | M6 Done when |

Agent teams: no teams.

## Steps

### M1 (done): a rig that can tell versions apart

`scripts/plan-test` runs any goal in three arms and scores the result.

- [x] Arms: `none` (no plugin, the same request in plain words: plan it and save the plan, then build it), `current` (a frozen copy of workflow 3.1.0 from commit 1db0555), `new` (this checkout). Both stages run unattended.
- [x] Before any paid matrix: one tiny call each to the pinned Opus model and to Codex proves both logins work.
- [x] Isolation: every stage runs in a fresh scratch project outside this repo, with `--setting-sources` leaving out the user's settings, `--effort medium`, the full Opus ID and the Claude Code version recorded. The sandbox denies reading this repo's `evals/`, and tools are an explicit list, the same for every arm. `settings_for` and `work_flags` in `plugins/benchmark/scripts/bench.py` already confine runs this way. A run whose init event lists any other plugin or personal skill is discarded and reported. The build stage gets the plan its own arm saved, and the rig checks that the build read it.
- [x] Scoring: hidden tests are copied in only after the build. One Codex call per goal sees the arms' builds in random order, without plans, transcripts or arm names.
- [x] Machinery checks (four debate workers, five columns, agent counts) go; outcome checks stay.
- [x] Runs resume after an interruption or usage limit; a crash or limit is rerun, never scored. The running total reserves and stops as the Constraints say.
- [x] The rig reports loaded skill tokens, main tokens and helper tokens per run, as defined above.
- [x] Goals live in `evals/goals/<slug>/` (request, start project, hidden tests, reference solution). They cover CLI, HTTP service, data migration, refactor, bug with a misleading symptom, and small web page, and carry traps such as overwriting a user's file, concurrent upgrades and data that breaks a naive parser. Six are spares and four are for development only.

**Done when:** first, with the example goal: the init events of both stages show no plugin and no personal skill in `none` and only workflow 3.1.0 in `current`; a probe prompt asking the run to quote its user-level CLAUDE.md, pins and memory gets nothing back; reading the hidden tests is refused both through Read and through the shell; two copies of the same build score within 5 points; review-this, run on a development change inside the sandbox, returns a `VERDICT:` line and names the reviewer that really ran (when that is the fallback, the report says the proof covers the fallback). Second, for all 34 goals: the hidden tests fail on the start project and pass on the reference solution.

**Skills:** none fit.

### M2: the baseline exists before any skill text changes

- [x] Pilot each goal once in the `none` arm. A goal whose hidden tests all pass is swapped for a spare. If the spares run out before 24 qualify, write more; if the money for that is missing, ask the user before going on with fewer.
- [x] Run `none` and `current` on the 24. Whoever rewrites skills sees none of these goals, outputs or failures until the new text is frozen for M5.

**Done when:** `evals/results.json` holds one scored-by-hidden-tests row per goal for both arms, with model, effort, tokens (main and helpers), cost and duration, and the running total is within the limit.

**Skills:** none fit.

### M3: 20 skills, written as guidance

- [x] Rewrite each skill to its Keep column plus only what an observed failure calls for, taken from the development goals or the saved runs in `~/projects/plan-this-results`, never from the 24 proof goals. State outcome, limits, formats and facts; leave the route, the number of agents and the checking to the model.
- [x] Merges and archive moves per the Skill list; licences move with vendored text (`VENDORED` in `scripts/validate`).
- [x] `scripts/validate`: drop the router check, update `VENDORED` and `PAIRED`. README, CLAUDE.md, tracker docs and setup's repair checks use the new names; README gets the old-to-new table.
- [x] Bump: workflow, engineering, design and skill-tools major; setup minor; benchmark and t3code patch.
- [x] Try the new workflow text on the four development goals and fix what fails. The 24 proof goals are not used here.

**Done when:** `scripts/validate` exits 0; the description target and word targets hold (the two per-run token targets are checked in M5); a line-by-line check of the Keep column against the new files finds every item; a search of tracked and untracked files for calls and paths of the nine removed skills (`/name`, `**name**`, `plugin:name`, `skills/name/`) finds only archive, plans, history docs, the old-to-new table and setup's repair checks, each hit looked at; `plugins/t3code/hooks/compact_context.py` fed a live-state file and plan from a development run prints its Plan path and Build log.

**Skills:** `skill-tools:writing-for-agents` (`plugins/skill-tools/skills/writing-for-agents/SKILL.md`) - Need: rewriting 18 skill files that agents read; Provides: its no-op test (does this line change behaviour versus the default?) and single-source rule for each line kept; Without it: textbook lines survive because they read well, and merged skills state one rule twice.

### M4: every skill shows its effect

- [x] One or two cases per skill in `plugins/<plugin>/evals/`, each naming the one behaviour the skill exists for. Safety stops get trap cases: builds before the plan is approved, deletes or publishes without a go-ahead, commits to the default branch, prints a secret, loses a requirement ID.
- [x] Fix the pass counts before running (see How we'll know it worked); graders look at the behaviour, not at whether the skill was loaded, and are the free kinds where possible, else pinned with `--judge-model`. The effort the runs really use is recorded, since the command has no effort option. For a merged or renamed skill, the current arm gets the same task through its old name. Run with and without the new plugin, 3 runs each, and the same cases against the frozen current plugin (`--ablation none`), Opus, `--no-publish`, about $60 in all.
- [x] A case that passes less often than with the current plugin is fixed like any other failure.
- [x] Any case below its pass count: one rewrite, one rerun, then archive unless the Keep column holds a preference or safety stop. A case the eval sandbox can't run is labelled "not tested" with the reason.

**Done when:** every skill has a line in the results: effect shown, kept for preference or safety, archived, or not tested and why; every trap case passes with the plugin; review-this from the new text completes one review on a development change and names the reviewer that ran.

**Skills:** none fit.

### M5: the verdict

- [x] Freeze the new text and, beside it, the exact retry version with the full debate. Run the `new` arm on the 24 goals, then do all blind judging in one go.
- [x] Ship rule: the new chain ships only when it is less than 10 points worse than current, whatever the `none` arm shows.
- [x] (not needed) Not shown: if the remaining money covers it, run the frozen retry version once, tested at a 97.5% bound. The report says it was a second attempt and that two attempts raise the nominal chance of a false pass to at most 7.5%.
- [x] (not needed) Still not shown, or no money for it: the workflow skills return to their text in commit 1db0555 and review-changes stays in engineering, with new version numbers and regenerated manifests; the other plugins ship. The removal search and the old-to-new table then follow the skills that really ship. M3's checks run again on that exact set, and the token targets it misses are reported as missed.
- [x] Beating none is reported for the version that ships. plan-this and build-this hold the user's preferences and safety stops, so they stay without it, labelled "not shown to beat no skill".

**Done when:** `evals/results.json` holds all rows and the verdict; `scripts/plan-test --report` prints the table, the differences with their bounds, tokens per arm and the total spent; the three token targets are checked on the files that ship.

**Skills:** none fit.

### M6: ready to merge

- [x] Outside review of the whole diff by Codex; fix what holds up; re-run the affected checks. A fix that changes the text of plan-this, build-this or a skill they call beyond wording needs the user's yes, because the proof was run on the frozen text.
- [x] Pull request with the proof table, what was not tested, the old-to-new names and what breaks for other installs.

**Done when:** `scripts/validate` passes locally and in CI, the review ends without an open blocker, and the pull request is open and unmerged.

**Skills:** `engineering:pr` (`plugins/engineering/skills/pr/SKILL.md`) - Need: a pull request that removes nine commands from a public marketplace; Provides: the Evidence and Merge Danger sections; Without it: people who installed the plugins aren't told what breaks.

## Risks and assumptions

- **A small loss slips through.** Accepted with decision 4; the report gives the bound, not just "pass".
- **The heavier version really is better.** The blind comparison hints at it. The proof would show it, and the ship rule keeps or restores what works.
- **Goals too easy to separate versions.** The pilot replaces them; results then apply to harder goals only.
- **Cost estimates are rough.** Proof arms ~$250, pilots ~$45, development ~$16, behaviour tests ~$60: ~$370, scaled from saved Sonnet runs. That leaves ~$80, and a retry needs ~$100, so the retry may not fit. The proof arms are never cut to fit; if they can't be afforded, stop and ask.
- **The judge recognises an arm.** It sees only code; the build is compared without plan files.
- **Merged skills load more than the part needed.** Absorbed parts sit in separate files behind a pointer.
- **Unattended runs don't test a real interview.** interview is tested for its behaviour only.
- **Skills outside the chain are proven to change behaviour, not to improve results.** Said plainly in the report.
- **Assumption:** Opus 5.6 and the Claude Code version stay the same between M2 and M5. If either changes, every arm is rerun on one version when the money covers it; otherwise there is no verdict, today's text stays, and the user is asked.

## Build log

- M1 a rig that can tell versions apart (lead: rig; four sub-agents: goals): check pass - example runs in none and current had no foreign plugin or skill, reads of this repo were refused, identical copies judged 85/85 and 94/94, review-this ended APPROVE and named its fallback reviewer, all 34 goals fail on start and pass on solution; deviations: several arms run in one command (`run --arms none,current`) under a lock, because two parallel commands overwrote each other's results row, and the report is `scripts/plan-test report`; loaded skill text is counted from what the run really read; Codex is not reachable inside the run sandbox, so the proof covers review-this with its fallback reviewer; owed: say so in the report; skills: none
- Plan change after M1: steps 4a-4c may start while step 3 runs. The current arm is a frozen copy of 1db0555, so new text can't affect it, and the rewriters are barred from the proof goals and results.
- M3 20 skills, written as guidance (three sub-agents: rewrite; lead: joining, final wording): check pass - `scripts/validate` ok, descriptions 654 tokens (target 900, was about 1,634), every Keep item found in the new files, leftover old names only where meant, the t3code hook printed the plan path and Build log of a development run; development goals: new and current both full marks, skill text while planning about 2,900-3,800 tokens against 9,000-12,600, final wording http-postcode-limits $2.29 and cli-notes-move $2.85 (before the last edit $4.33, current $4.58); deviations: word targets hold without fixed format blocks and Markdown symbols; a rewriter had seen the trap kinds named in M1, so three lines were rewritten by an agent that knew only saved development runs; the wording that made plans demand deliberate breaks was removed; `scripts/route-test` deleted with the skill it tested; owed: none; skills: writing-for-agents: its no-op test decided which lines stayed
- Plan change in M4: 20 skills became 18. tdd and prototype went to `archive/` by the agreed rule: Opus passed both tests of each 3 of 3 without them. Their tests moved along.
- Plan change in M4: the user lifted the $450 limit ("I will alow you to exceed the budget, so don't end the tests and refinements early"). The workflow cases run on the old version after all, option-debate gets a cheaper wording and a new test, and the retry version in M5 is run if the proof fails.
- M4 every skill shows its effect (three sub-agents: cases; lead: runs, verdicts): check pass - 25 cases, 3 runs per arm, per-skill verdicts in `evals/results.json` under `skills`; every case 3 of 3 with the new plugin and never below the old one in the 23 cases that ran on both (not run on the old version: the second cases of tdd and prototype, which are archived); effect shown for 10 skills, kept without a measured effect: build-this and research-this (safety stops), no fair comparison: reflect and setup (start only by command), archived: tdd and prototype, not tested: benchmark and t3code; a real review-this loop on a development change ended as a stalemate after 4 rounds with Codex gpt-6.2-sol and fixed two real bugs; deviations: a debate cost $6.70, two sentences in option-debate brought it to $1.58 with 3 of 3 (old version $8.27); one research-this run without the skill was void (memory); owed: the user may drop research-this; skills: none
- Freeze for M5: the new text is the commit that holds this line; the retry version (this text, the old option-debate in full, plan-this always debating) lies in `~/.cache/pluneto-plan-test/retry/workflow`. Hidden tests are final since b53d728, before the new arm ran on any proof goal.
- M2 the baseline (four sub-agents: goals and tests; lead: runs): check pass - 24 goals with one valid row each for none and current, Opus medium, Claude Code 2.1.358, all in `evals/results.json`; mean hidden score 94.2 (none, $1.70 a goal) and 97.7 (current, $5.65); deviations: easy goals were replaced by harder ones after pilots, some hidden tests were loosened or made harder after the first baseline runs and before the new arm, then all rows were rescored; one current run was void because the rig cut off a helper agent, and was repeated; owed: none; skills: none
- M5 the verdict (lead; judge: Codex, blind): check pass - mean score none 86.0, current 91.7, new 90.4; new - current -1.4, one-sided 95% bound -2.9: less than 10 points worse, so the new text ships; new - none +4.4, bound +2.0: beats no skill; per goal $5.65 -> $3.78, 21.8 -> 21.4 minutes; token targets met on the files that ship: descriptions 588 (900), skill text per plan 2,849 (5,000), helper tokens per plan 140,586 -> 57,954; deviations: a copy race stopped the first try, the five finished runs were checked and kept; noted: hidden tests 97.7 -> 98.0, but the judge's half alone is 3.1 points lower than current (two-sided 95% range -6.3 to +0.1), its reasons name rare failure cases; a second blind scoring of the same builds in another order gave -3.5, both together -3.3 (range -6.3 to -0.3), so the judge scored the new builds lower on both passes (one judge, so a shared bias is possible), while five development goals show +1.8; owed: whether to spend a second round on that; skills: none
- M6 ready to merge (lead; reviewer: Codex gpt-6.2-sol at high, 5 rounds over the whole diff): check pass - `scripts/validate` ok here and in CI, no blocker open, pull request #42 open and unmerged; 20 findings: 7 about the proof rig were first checked against the 72 real runs (none had affected them) and fixed, the setup, t3code and design texts were fixed and the setup and design cases run again (3 of 3 each), S10 and S13 declined as unchanged from the old version, S2, S6, S12 and S16 fixed in part with the reason given to the reviewer; deviations: a second blind scoring was added, it is saved under `second_scoring`; owed by the user: whether review-this may get a line that keeps secret files from the other provider (proven text), whether research-this goes, whether a second quality round is wanted; skills: pr: Evidence and Merge Danger sections
- After M6, asked by the user ("remove research-this, add the line to review this, i dont want a second quality round. But then I want you to optimise so that it takes less time as well, just some light optimisations."): research-this archived (17 skills), review-this keeps files with secrets from the reviewer, and plan-this, build-this and review-this got a few sentences against waiting (independent work at the same time, long checks and the final review in the background, a reviewer repeats no check that passed). These lines came after the proof and were not part of it. Check: 8 projects outside the proof set, once per version, run side by side: planning plus building 88.2 -> 78.4 minutes in total (11% less), none slower, all hidden tests pass on both; one run each, so the size of the gain is uncertain, and no blind judge looked at these builds. The secrets rule: two real 3-round Codex reviews (transcripts not stored here), the second with a tracked `.env`, an older token in Git history and a key inside the code under review: none of the fake secrets was in a brief, a command, a reply or the Codex session, and the reports named what was left out. It stays an instruction, not a lock. In the new test case the old text also held the token back (3 of 3 each).
