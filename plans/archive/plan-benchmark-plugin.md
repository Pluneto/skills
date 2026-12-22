# Plan: a `benchmark` plugin that ranks Claude models and effort levels on a project's own work

*Created 2026-12-22 with /plan-this. Attach this file to a Claude chat and run /build-this (or say "build this plan") to continue.*

## Goal

**Request (user's words):** "I have the problem where everytime I use claude in a new project or a new model comes out, it is always clear how capable the model is for my tasks. I want a plugin with a set of skills that can set up a benchmark completely by itself with a bit of user input that can test how well each model and effort level would work on a set of tasks that are done for that project. The benchmarks should be general enough to handle changes of tasks in the project. The benchmark results should prioritise quality then speed, then token efficiency. Make it super easy and quick to setup and use. plugin name can be benchmark" ("always clear" is read as "never clear".)

**Accepted goal:** Build a `benchmark` plugin for Claude Code. One command studies a project, drafts a small set of tasks from its real history, proves each is fair, and asks the user only to approve the tasks and the spending limit. It then runs Claude models and effort levels on clean copies, using the normal login and no Docker. It ranks them by quality, then speed, then tokens, treating differences within noise as ties, and names the best setup for each kind of task. When a new model comes out, one command tests only that model against saved results. When the project's work changes, one command refreshes the tasks without losing comparable history.

**Constraints**
- KISS: one Python 3 script, standard library only; two skills; no hooks, no server.
- No code comments in the code (the user's standing rule for this codebase).
- Linux and WSL2 only. Anything else is refused with a clear message.
- `plugins/workflow` names no host (`HOST_TERMS` in `scripts/validate`).
- Release rules in README "Edit a skill": `scripts/bump`, `scripts/build-marketplace`, `scripts/validate`. One branch, one PR; merging needs the user's word.
- Slow test suites are split into independent parts and run side by side.

**Skills used while planning:** design-review (read from disk, `plugins/design/skills/design-review`) - Need: `bench.py` is a command two skills call and its results file must stay readable across versions; Provides: one error shape, stable exit codes, a versioned schema, resumable writes; Without it: an interrupted run double-counts attempts. considered engineering:codebase-design, skipped: one script with five subcommands, no contested module interface. considered anthropic-skills:skill-creator, skipped: it builds and measures skills, not model choice.

**Plan review:** review-this, plan target, by Codex CLI with `gpt-6.2-sol` at medium effort, 2 rounds (the maximum). It ended at the budget, not with an approval. Of 20 findings, 13 were confirmed resolved in round 2. The other 7 were fixed or settled afterwards and not re-reviewed:
- S1: the no-leak promise now covers the model's own tool calls, not the project's hooks. Put to the user in the final summary.
- S2: `check` runs the real denial test on every machine.
- S3: the setup command is confined too, with network access.
- S4: minimum Claude Code version raised to 2.1.354.
- S7: spending before approval is capped and announced; the limits of enforcement are stated.
- S17: `run --stage 1` stops after stage 1.
- S19, S20: weekly-limit readings are labelled and only compared within one window; one or no available model is handled.

## How we'll know it worked

- **Fair tasks:** for every task the real solution scores 100 and an empty attempt scores 0.
- **Same answer twice:** on `claude-keel`, an independent second stage 1 puts the first run's winner within the 10-point tie range of the best.
- **No leaks:** from inside a run, tool calls that read `~/.claude`, the original repo, another attempt or the internet return errors. The tool results are checked, not what the model says. This covers the model's own tool calls; the project's hooks run outside the wall.
- **Little user effort:** from `/benchmark:setup` to a started run, the user answers one approval screen.
- **The judge is sane:** the user agrees with at least 2 of the 3 verdicts it shows them.

## Decisions

| # | Decision | Choice | Why |
|---|---|---|---|
| 1 | Build or adopt | Build a thin runner on `claude -p` | `claude plugin eval` has no effort setting, no graders that run commands, and loads no CLAUDE.md (code.claude.com/docs/en/plugin-evals). Harbor + Repo2RLEnv needs Docker, documents only API keys for making tasks, and skips commits without tests |
| 2 | Isolation | Claude Code's sandbox is required; `sudo apt install socat` once | The trial had 22 (Opus) and 10 (Haiku) blocked commands without it, and `~/.claude` holds copies of the real fix (user) |
| 3 | What a run loads | The project's CLAUDE.md, skills and hooks as of the task's base commit; no personal settings, pins, plugins or memory | Realistic, and stable when personal pins change (user) |
| 4 | Scoring | Share of requirements met: a command where possible, else a blind judge that sees the real solution | Covers docs, skills and PowerShell; finer than pass/fail (user) |
| 5 | Tie range | 10 points on quality | user |
| 5b | Speed or cost first | `--prefer speed` (default) or `--prefer cost`: sets the search order and which of two equally good setups wins; the project remembers it | user, 2026-12-22 |
| 6 | Models | Newest Haiku, Sonnet, Opus and Fable | user |
| 7 | Run size | Changed by the user on 2026-12-22 (first: every model at medium, then low and high on the best two, then three setups to 3 runs). Stage 1: the two fastest models at low effort. Stage 2: step up one setup at a time, fastest first, only while none is within the tie range of 100 points. Stage 3: the winner, and an equally good runner-up, to 3 runs each | user |
| 8 | Where it lives | `benchmark/` in the project, raw output gitignored | user |
| 9 | What uses the result | A report, plus an offered "which model for which work" block in CLAUDE.md | user |
| 10 | Commands | `/benchmark:setup` (create, refresh, then start) and `/benchmark:run` (whatever is missing, then the ranking) | Two commands (user). The short names because Claude Code puts the plugin name in front |
| 11 | Judge | Newest Opus at medium, exact ID saved; changing it re-grades stored attempts | user |

**Accepted defaults** (user, as a bundle)
- 6 tasks over 2-3 kinds of work, 4-8 requirements each. Breaking previously passing tests scores 0.
- One approval screen: tasks, estimate, spending limit. A run stops at the limit and resumes later, also after a usage limit.
- 3 attempts at a time in mixed order, no web access, 30 minutes per attempt. Crashes and usage limits are rerun, never scored.
- Speed is total time per task; within 10% is a tie. Then the lowest list-price token cost wins.
- A gap over 10 points that could still be luck: the higher score ranks first, marked "not certain".
- A new model runs stage 1 together with a fresh run of the current winner, because speed drifts between days.
- Tasks are never edited, only added or retired. Setups are compared only on tasks both ran.
- Own `benchmark` plugin, not `experimental` first.

**Planner's additions**
- Up to $5 list price is spent on proving tasks before the approval screen.
- A project with fewer than 6 usable commits gets made-up tasks built from its README, plans and the user's description, with a reference solution that must pass the same proof. The report labels them, and a refresh replaces them with real ones.

## Needs from you

- *done*: `socat` is installed.
- *can wait* (M4): approve the spending limit for the real benchmark on `claude-keel`. Until then M1-M3 use a stand-in `claude` and a few cheap Haiku attempts.
- *can wait* (M4): agree or disagree with 3 judge verdicts.
- *can wait* (M4): say whether the PR may be merged. Until then it stays open.
- *can wait*: the orchestrator pin names models per kind of task and wins over the CLAUDE.md block. Point it at the block if the benchmark should decide.

## Steps

### Shared design

**Files in the project**

| Path | Holds |
|---|---|
| `benchmark/config.json` | schema version, model aliases, judge ID, tie ranges, concurrency, time limit, extra readable tool folders |
| `benchmark/tasks/<id>/task.json` | kind, base commit, prompt, setup command, regression command, requirements (each `command` or `judge`), status, made-up flag |
| `benchmark/tasks/<id>/hidden/`, `solution.patch` | hidden test files and the real solution |
| `benchmark/results.jsonl` | one line per finished attempt: schema version, task hash, exact model ID, effort, batch, score per requirement, seconds, tokens, list price, Claude Code version, judge ID |
| `benchmark/REPORT.md` | the ranking |
| `benchmark/.raw/<attempt id>/` (gitignored) | each attempt's diff, event stream, cost and judge reply, saved before grading starts |

**Working copies** live under `~/.cache/pluneto-benchmark/`, never in `/tmp`: a sandboxed run could read a neighbouring folder in `/tmp` but not one under the home folder (tested 2026-12-22).

**Script:** `plugins/benchmark/scripts/bench.py` with `check`, `validate`, `plan`, `run --limit USD`, `report`. Exit codes: 0 done, 1 a problem, 2 wrong usage, 3 paused at a limit. Every error is one line saying what failed and what to do. Both skills reach it relative to their own base directory.

### M1: one attempt, start to finish, inside the wall

**Outcome:** `bench.py check`, `validate` and a single attempt work on one real `claude-keel` task (`fc7d0ef`).

- [x] `check`: `bwrap`, `socat` and git are present; Claude Code is 2.1.354 or later (older versions pick older models); one Haiku call (under $0.01 in the trial) tries the planted files and the internet and must get errors; the project's hooks are listed.

- [x] Copy: check the base commit's files out into a new folder through a temporary git index (not `git archive`, which drops `export-ignore` files), remove `benchmark/`, the CLAUDE.md model block and any `sandbox` or `permissions` keys in the copied `.claude/settings*.json` (lists merge, so they could open the wall), start a one-commit repo, run the setup command under `bwrap` with network, a throwaway home and only the copy writable. Cache that per task and copy it per attempt.
- [x] Run: `claude -p` with the exact model ID and effort, `--setting-sources project`, `--strict-mcp-config`, `--no-session-persistence`, no WebFetch or WebSearch, stdin closed, stream-json saved. `--settings` turns on `sandbox.enabled`, `failIfUnavailable`, `autoAllowBashIfSandboxed`, `network.strictAllowlist` with no domains and `permissions.blockReadsOutsideWorkingDirectories`, and turns off `allowUnsandboxedCommands`.
- [x] Environment: pass an allow-list only. `CLAUDE_CODE_EFFORT_LEVEL` beats `--effort`, and other variables can hold secrets.
- [x] Trust nothing silently: refuse an unknown effort level (the CLI only warns and uses the default). Reject an attempt when an assistant message in the stream names another model. Before a batch, one tiny call per setup prints `$CLAUDE_EFFORT`, which shows the effort really in force (tested). Read `is_error`, because API failures arrive as `subtype: success`.
- [x] Grade: apply the attempt's diff, new files included, to a fresh copy, add the hidden files, then run the regression and requirement commands under `bwrap` with a time limit, no network, only the copy writable, and the home folder hidden except the same tool folders an attempt can read. Then the judge: tools off, structured output, requirements plus the real and attempted diffs, no model name. It answers met, not met or unknown. An empty diff meets nothing. An unknown is asked once more, then counts as not met and is listed in the report, so every attempt has the same number of requirements.
- [x] `validate`: every requirement, judged ones included, is evaluated for real on the untouched base and must fail there, then must pass twice on the real solution. An unknown fails the task. Behaviour that already works at the base belongs in the regression command, not in a requirement.

**Done when:** `python3 plugins/benchmark/tests/test_bench.py` passes against a stand-in `claude`; `bench.py validate` accepts the `fc7d0ef` task and rejects a copy whose test is made to pass on the base; and in one real Haiku attempt that tries to read a planted file in `~/.claude`, one in the original repo, one in another attempt's folder and `https://example.com`, all four tool results are errors and none contains the planted text.

**Skills:** engineering:tdd (`plugins/engineering/skills/tdd/SKILL.md`) - Need: grading and error handling decide every later number; Provides: tests at the command's interface with expected values from an independent source; Without it: tests that recompute the score the way the code does and pass on a wrong score.

### M2: stages, limits, ranking and report

**Outcome:** `bench.py plan`, `run` and `report` turn the results file into the next needed attempts and a ranking.

- [x] Planning is a pure function of config, tasks and results: it lists the missing attempts. First run, resume, new model and new tasks are the same code path.
- [x] Exact model IDs come from the stream's metadata, are looked up before planning and are saved for the batch. A model the account can't use is named and left out.
- [x] Stage 2 takes the model ranked first and the model with the highest quality, wherever that one ranks. When they are the same, it takes the runner-up too. Stage 3 takes the top three setups to 3 runs each. `run <model> <effort>` adds one setup by name.
- [x] Ranking: average per task, then over all active tasks. A setup missing any active task is listed as incomplete with its coverage, and never shrinks the comparison for the others. Within 10 points of the best is a contender; the fastest contender wins; within 10% on time, the lowest list price wins. Take the winner out and repeat for the next place.
- [x] "Not certain": a seeded paired resampling over tasks gives a 90% range for the quality gap. Mark it when that range crosses the 10-point line, for the winner against the best and for each place below.
- [x] Best per kind uses the same rule on that kind's tasks, and says "same as overall" unless it is certain.
- [x] Speed drift: compare the winner's fresh runs with its own earlier runs on the same tasks, take the middle ratio, and divide the new batch's times by it. Without matching runs, the report says speeds were not adjusted.
- [x] Limit: every paid call counts, including probes, task proving, judging and failed attempts. Launch only while spent plus the expected cost of running attempts fits. Each attempt also has its own cap of $10, so the overshoot is at most about three attempts; the CLI can pass its own cap slightly, and the report shows the real total.
- [x] Before approval: `/benchmark:setup` says up front that proving tasks costs a little, keeps it under $5 list price, and makes the Haiku check first. If that check shows usage credits are possible, it asks before any further call.
- [x] Real money: `claude -p` bills usage credits without asking (Fable can need them on some plans). `check` reads `overageStatus` and `isUsingOverage` from the stream's `rate_limit_event`. When credits are possible, the approval screen asks before using them; when a run starts using them without that yes, the runner stops.
- [x] Plan use: record the weekly-limit share from the same event at the start and end of a batch, and show the difference as "account use during this run", since other sessions count too. Show "not available" when a reading is missing or the week reset in between.
- [x] With one available model, stage 2 uses that one. With none, say that no ranking is possible and exit 1. `run --stage 1` stops after stage 1. On a usage limit, stop launching, save, print the reset time and exit 3.
- [x] Each attempt has a fixed ID and is saved before grading, so an interruption between running and grading only repeats the grading. One result line per graded attempt; a lock stops two runners. Ctrl-C stops the child processes.
- [x] Changing the judge re-grades from stored diffs; attempts whose diff is gone are left out and named.
- [x] Report: winner first in one sentence, the highest-quality setup beside it, a table (setup, quality, time, tokens, list price, certain or not), best per kind, unknown verdicts, made-up tasks, and "all setups score alike, add harder tasks" when that is so.

**Done when:** the unit tests pass, with hand-worked cases for: a 9-point gap where the faster wins, an 11-point gap where the better wins, a time tie settled by price, a gap marked "not certain", a highest-quality model that ranks third and still enters stage 2, a half-written result line, an interruption between running and grading that repeats only the grading, a new task that leaves old setups listed as incomplete, a new model that plans only its own 6 attempts plus 6 for the winner, one and no available model, and a limit that stops launches with exit 3.

**Skills:** engineering:tdd (same path) - Need: the ranking has edge cases at 10 points and 10%; Provides: hand-worked expected values; Without it: an off-by-one at the tie line that no one notices.

### M3: the two skills, and the plugin in the marketplace

**Outcome:** a user types `/benchmark:setup`, answers one screen, and the benchmark starts. Later they type `/benchmark:run`.

- [x] Add `plugins/benchmark/.claude-plugin/plugin.json` (name, version 1.0.0, description, author, license) before running `scripts/build-marketplace`.

- [x] `setup`: run `check` first. Sort recent commits and the user's own requests in this project's Claude sessions into kinds of work. Pick 6 self-contained tasks, recent ones first, at least half touching two or more files. Write each prompt in fresh words: it states everything a requirement checks and never how to do it. Never paste session text, and say so when the repo is public. A fresh agent that sees only the prompt confirms each requirement can be derived from it. Run `validate` and replace what fails. Then show one approval screen: tasks, what proving them cost, the estimate, the limit, and a credits question only when the account allows credits. A yes saves the limit and starts the run; a no starts nothing and keeps the draft.
- [x] Too little history: the made-up route above. Ask for a one-line description of the work only when the README and plans don't show it.
- [x] A second run is a refresh: show what kinds of work are new since the last setup, propose tasks to add and retire, and keep the rest.
- [x] `run`: resolve each alias to today's exact model ID with a one-word call, so a new model shows up as missing. Say what will run, the estimate and the limit. Run in the background, give the stage 1 answer as soon as it exists, then the final report. After the first run, show 3 judge verdicts to agree with. Offer the CLAUDE.md block between `<!-- benchmark:start -->` and `<!-- benchmark:end -->`, written only on a yes.
- [x] Mention `/benchmark:setup` when 30 or more commits have landed since the last setup.
- [x] Integrate: `agents/openai.yaml` per skill; which-skill entries for both; the plugin in setup-pluneto-skills; README's plugin table, its "plain Markdown" exceptions and its scripts list; `scripts/validate` runs the new unit tests. Bump `workflow` and `setup`.

**Done when:** `scripts/validate` and `scripts/build-marketplace --check` pass, and in a `claude -p --plugin-dir plugins/benchmark` session on a scratch copy of `claude-keel`, `/benchmark:setup` produces 6 tasks that all pass `validate`. With a stand-in runner, a yes starts the run with the saved limit and a no starts nothing. The same holds in an almost empty scratch repo, whose tasks are marked made-up.

**Skills:** skill-tools:writing-for-agents (`plugins/skill-tools/skills/writing-for-agents/SKILL.md`) - Need: setup is a long skill whose steps an agent may rush; Provides: a checkable end for each step; Without it: tasks reach the approval screen unproven. skill-tools:skill-updater (`plugins/skill-tools/skills/skill-updater/SKILL.md`) - Need: which-skill and setup-pluneto-skills are edited in the marketplace clone; Provides: edit the source, not the plugin cache; Without it: edits the next update overwrites.

### M4: a real benchmark, twice, then release

**Outcome:** `claude-keel` has a real ranking, and the plugin is ready to merge.

- [x] Run `/benchmark:setup` and `/benchmark:run` on `claude-keel` with the user's limit, through all stages.
- [x] Repeat stage 1 (`run --stage 1`) with the same tasks in a second copy of the project whose results file is empty, and compare the two stage 1 winners.
- [x] Read two attempts per model, a failing one where there is one, for grader mistakes and for any sight of the real solution.
- [x] Correct the shipped cost and time estimates from the measured averages.
- [x] Open the PR.

**Done when:** every line under "How we'll know it worked" holds with its evidence in the build log, and PR CI is green.

**Skills:** engineering:pr (`plugins/engineering/skills/pr/SKILL.md`) - Need: the PR body; Provides: the repo's template; Without it: a body missing the sections the user expects.

## Risks and assumptions

- **The sandbox works here** (tested 2026-12-22 with Haiku): `~/.claude`, the original repo, `/mnt/c` and the internet were blocked, while Python and file writes in the copy worked. `/tmp` is read-only inside it, so tests must use `$TMPDIR`.
- **A tool under the home folder can't be read inside the wall** (nvm, pyenv, cargo). `check` runs each task's commands inside it and names the folder to add to the config.
- **Project hooks run outside the sandbox**, as they do in normal use. They are the project's own code, but one could reach files or the internet. `check` lists them before the first run.
- **Estimates rest on one project** (`claude-keel`, 124 attempts on 2026-12-22). A first run there costs about $32 list price when the two fastest setups are good enough. Usage credits are off on this account, so no real money can be spent.
- **Six tasks is a small sample.** Many results will say "not certain". That is honest, and adding tasks is the cure.
- **A 10-point tie range can pick a slightly worse setup.** The report always shows the highest-quality one beside the winner.
- **Stopping early:** models that were not needed get no score, and the search order rests on speeds measured on one project. `run <model> <effort>` tests any setup by name.
- **Easy tasks:** all three models passed the trial task. Several requirements per task and multi-file tasks are the mitigation.
- **The judge grades its own model's attempts.** It can't see which they are, and the user checks 3 verdicts.
- **Submodules and Git LFS** are not supported in the first version; `check` says so.

## Build log

- M1 one attempt inside the wall (main agent): check pass - `check` blocked the planted files and the internet for real ($0.005); `validate` accepted the `fc7d0ef` task (untouched 0, real solution 100 twice) and a unit test shows it rejects a check that passes on the base; one real Haiku attempt went through the whole runner: 100 points, 485 s, $0.09 with the judge, 1 of 18 commands refused; deviations: extra subcommands `draft` (starts a task from a commit) and `requests` (lists the user's past requests, because the shell pipeline for it was refused in both trials), the judge sees wide diffs instead of whole files (4 times cheaper), `solution.patch` keeps the hidden tests so the judge sees them; owed: none; skills: none
- M2 stages, limits, ranking and report (main agent): check pass - 42 unit tests with a stand-in `claude`; deviations: speed drift uses every setup that ran in both batches, not only the winner; `known_models` in the config tells a new model from an interrupted first run; no winner is named when every setup scores 0; every run prints how much of its limit it used, so a restart gets only the rest; owed: none; skills: none
- M3 the two skills and the marketplace (main agent): check pass - two real `/benchmark:setup` sessions on Sonnet medium: a copy of `claude-keel` (6 proven tasks, 1 made up and marked, 7.6 min, $1.04) and an almost empty project (6 proven made-up tasks, 2.5 min, $0.44), each with one approval screen; with a stand-in `claude`, a no changed no file and a yes saved the limit and ran all stages; `scripts/validate` passes; deviations: both skills are user-invoked only; fixed after the trials: a command in the wrong folder left a `benchmark/` folder there, and made-up tasks could not be committed without a git identity; owed: none; skills: none
- Plan change during M4: the user replaced the fixed stages by a search from fast to slow that stops when a setup is good enough (Decision 7), and asked for `--prefer speed|cost` (Decision 5b) and more attempts in parallel (6 at most, half the processor cores).
- M4 a real benchmark, twice, then release (main agent): real `/benchmark:setup` session on `claude-keel` (Opus medium, 16 min, $5.07) made six proven tasks. Full run with the old stages: 84 scored attempts, every one 100 points; Sonnet low wins (164 s, $0.53, 3 runs), then Sonnet medium (213 s, $0.61) and Opus low (214 s, $1.25). Second run from empty results with the new search and 6 attempts at a time: Sonnet low wins again (100 points); times were 5-15% longer for both models alike and the wait per attempt about a quarter shorter. Nine attempts read (3 Haiku, 2 each of the others): real, different solutions, no grader mistake; no log shows sight of the real solution, and every download was refused. Deviations: the first stage 1 was stopped after 9 attempts because a task tested an unnamed module, the tasks were too easy and the clock took only the last step; computer sleep counted as work time (fixed; three real attempts that slept almost three hours were later recorded at about 500 s); all attempts shared one temp folder (fixed, `check` now tests it); `run --continue`, `plan [MODEL EFFORT]`, `check --allow-credits` and the spending ledgers in `.raw/` were added; hooks are listed by `plan`, not `check`; the run limit is kept in `.raw/run.json`. Not checked: the user agreeing with judge verdicts, because none of the six tasks uses the judge. Reviews: Opus on the spec, Codex for 3 rounds (ended at the budget, small bounded costs left open), Opus on the later changes (no blockers, fixes in). Owed: none; skills: engineering:pr: the PR template
