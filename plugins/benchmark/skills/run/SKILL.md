---
name: run
description: Run what the benchmark is missing (a new model, new tasks, an interrupted run) and show which model and effort level is best here.
argument-hint: "optional: a model and an effort level, such as opus xhigh; --prefer speed or cost"
disable-model-invocation: true
---

# Run the benchmark

One command for the first run, a new model, new tasks and an interrupted run: it works out what is missing from the saved results and runs only that.

`bench` below is `python3 <this skill's base directory>/../../scripts/bench.py`, run from the project's root. Report its numbers as it prints them; never score, rank or edit results yourself.

## 1. See what is missing

Without `benchmark/tasks/`, say that `/benchmark:setup` comes first and stop. Run `bench plan --json`, with the model and effort when the user named one.

`--prefer speed` or `--prefer cost` decides which setups are tried first and which of two equally good ones wins. When the user gave it, or said which matters more, pass it to `bench plan`, `bench run` and `bench report`; without it the project keeps its last choice, at first speed.

- `unfinished_left_usd` is above 0: the last approved run was cut short with that much of its limit left. Unless the user asked for something else, run `bench run --continue` in the background without asking and go to step 3.
- `attempts` is 0: go to step 4, and say nothing was missing. A changed `--prefer` alone can already give another winner.
- `commits_since_setup` is 30 or more: mention in one line that `/benchmark:setup` can refresh the tasks. Carry on.
- `unavailable` names a model: say so.

Done when you know what would run and what it would cost.

## 2. Agree on the limit

Say what will run and why (first run, new model, new tasks, or the rest of an interrupted run), with `likely_usd`, and `most_usd` when it is higher: that is the cost when only the slowest setups are good enough. Give `likely_minutes` too. Ask one question: the limit, recommending `likely_usd` rounded up to the next $10. A limit the user gave with the command is that answer. Name `hooks_outside_sandbox` when there are any.

Then run `bench run [model effort] --limit <limit>` in the background.

Done when it runs, or the user said no.

## 3. While it runs

It starts with the two fastest models at low effort (the cheapest with `--prefer cost`), and steps up one setup at a time while none reaches 90 points. Each setup does each task once. It prints a line per attempt and an answer after each step. Pass on the first answer when it appears, marked as a first impression, and each step up in one line. Between those, stay quiet and leave the machine alone: other heavy work slows the attempts and spoils the times.

- **Exit 3** is a pause: the usage limit, the spending limit or paid credits. Everything is saved. Say which, and when it can continue: after a usage limit with `bench run --continue`, after a spending limit with a new limit from the user.
- **Stopped from outside** (Claude Code ends a background command after about two hours, or the computer slept): run `bench run --continue` in the background without asking. It goes on with what is left of the approved limit.
- **Exit 1** is a problem: show its line and fix what is yours to fix.

Done when it printed `done`, or paused.

## 4. Report

Run `bench report`. Tell the user, in this order:

1. The winner in one sentence, with its points, time and price per task, and "not certain" when the report says so.
2. The highest-quality setup, when it is another one, and what it costs in time.
3. The table, and the best setup per kind of work where it differs.
4. Each note that changes how far to trust the result.

**After the first full run,** show three of the judge's verdicts from `benchmark/.raw/*/judge.json`, at least one of them "not met", each with the requirement, the relevant lines of the attempt's `diff.patch` and the judge's reason. Ask whether the user agrees. For each no, offer to retire that task, which `/benchmark:setup` then replaces.

**Then offer** to put the result into the project's CLAUDE.md, so agents that pick models for sub-agents follow it. On a yes run `bench report --claude-md`. Instructions the user pinned or wrote elsewhere that name models win over that block: say so when you know of any.

Done when the report is given and the offer is answered.
