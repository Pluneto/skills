---
name: run
description: Run what the benchmark is missing (a new model, new tasks, an interrupted run) and show which model and effort level is best here.
argument-hint: "optional: a model and an effort level, such as opus xhigh; --prefer speed or cost"
disable-model-invocation: true
---

# Run the benchmark

`bench` is `python3 <this skill's base directory>/../../scripts/bench.py`, run from the project's root. It runs only what is missing. Never score, rank or edit results yourself.

Without `benchmark/tasks/`, say that `/benchmark:setup` comes first and stop.

## What would run

`bench plan [model effort] --json`:

- `unfinished_left_usd` above 0: an approved run was cut short. Unless the user asked for something else, `bench run --continue` in the background, without asking.
- `attempts` is 0: nothing is missing, go to the report.
- `commits_since_setup` of 30 or more: mention that `/benchmark:setup` can refresh the tasks.
- Name anything in `unavailable` and `hooks_outside_sandbox`.

`--prefer speed` or `--prefer cost` decides what is tried first and which of two equally good setups wins. Pass on the user's choice to `plan`, `run` and `report`; the last two remember it.

## The limit

Say what will run and why, with `likely_usd`, `likely_minutes` and, when higher, `most_usd`. Ask one question: the limit, recommending `likely_usd` rounded up to the next $10. A limit given with the command is the answer. Then run `bench run [model effort] --limit <limit>` in the background.

## While it runs

It starts with two setups at low effort and steps up while none reaches 90 points. Pass on the first answer, as a first impression, and each step up. Do no other heavy work: it spoils the times.

- **Exit 1**: show its line and fix what is yours to fix.
- **Exit 3**: paused, everything saved. Say why. After a usage limit, `bench run --continue` once it resets. After the spending limit, a new `--limit` from the user. After paid credits, the same with `--allow-credits` if the user allows them, else `--continue` once the plan's limit resets.
- **Stopped from outside** (the two-hour limit on background commands, or sleep): `bench run --continue` in the background, without asking.

## Report

From `bench report`, in this order: the winner with points, time and price per task, and "not certain" if it says so; the highest-quality setup if another; the table and any different best setup per kind of work; the notes that affect trust.

After the first full run, show three judge verdicts from `benchmark/.raw/*/judge.json` (not the `proof-*` folders), at least one "not met", with the requirement, the lines from that attempt's `diff.patch` and the reason. Where the user disagrees, offer to retire the task; `/benchmark:setup` replaces it.

Offer to put the result into the project's CLAUDE.md, for agents that pick models: `bench report --claude-md`. Model rules the user wrote elsewhere win over that block; name any you know.
