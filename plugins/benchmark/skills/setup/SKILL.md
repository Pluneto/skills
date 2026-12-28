---
name: setup
description: Build or refresh a benchmark of Claude models on this project's own tasks, then start it.
argument-hint: "optional: what kind of work matters most, --prefer speed or cost"
disable-model-invocation: true
---

# Set up the benchmark

Turn the project's real work into six tasks proven fair, get one approval, and start the run. Before the approval, ask only about paid credits.

`bench` is `python3 <this skill's base directory>/../../scripts/bench.py`, run from the project's root. It does the proving, running and scoring: never do those by hand, and never edit `benchmark/results.jsonl` or `benchmark/proof.json`. Exit 1 is a problem, exit 3 a pause.

## Check the machine

Tell the user that setting up costs at most $5 at list price, and run `bench check`. If it fails, show its line and stop. If it says paid usage credits are POSSIBLE, or pauses because they are in use, ask before going on (a yes is `bench check --allow-credits`).

## Choose the work

The user's requests (`bench requests`) show what matters, recent commits supply the tasks. Requests can hold private details, so nothing from them goes into a task. Settle on two or three kinds of work, named as the user would.

**Refresh** (active tasks exist): add tasks for work new since `setup_commit` in `benchmark/config.json`, retire those for work that stopped, keep the rest.

Six active tasks, at least two per kind, since one task can't give a kind its own winner. Pick commits that:

- do one thing a prompt can describe on its own;
- changed about 20 to 400 lines, with three of the six touching two or more files besides tests and changelogs;
- are recent, so models are unlikely to have seen them;
- work offline once dependencies are installed.

With fewer than six usable commits, make up the rest as [made-up-tasks.md](made-up-tasks.md) says.

**Retire** with `"status": "retired"`. Editing a task discards its results, so one that has results is retired and drafted under a new id.

## Write the tasks

`bench draft <id> <commit> --hidden <test files from that commit>`, then fill in `benchmark/tasks/<id>/task.json`:

- **`title`**, and **`kind`** in the same words for each task of a kind.
- **`prompt`**: what a user would ask, in fresh words. It states every rule, name and file that is checked, and never how the real commit did it. When the full test suite takes over two minutes or can't run in a sandbox (tmux, containers, a browser, the internet), it names what to run instead, or a hanging suite decides the times.
- **`setup`**: the command that installs dependencies, or empty. Only this command has internet access.
- **`regression`**: existing tests that pass before and after the change, the smallest set that covers the area, under a minute, joined with `&&`. A failure scores the attempt 0. Empty only when there are none.
- **`requirements`**: four to eight separate things that can be missed. `{"id", "text", "check"}` when a command can decide it: exit 0 means met, and it may run the hidden files. `{"id", "text"}` when only reading can: a judge reads the diffs. Prefer commands.

A fair requirement is:

- **False on the untouched code**, and **asked for** by the prompt, not a matter of taste.
- **Hard enough to tell models apart.** At most two per task are the obvious case. The others are what a hurried developer misses although the prompt implies it: interplay with existing features, state that must survive, bad input, a failure halfway, the second run. The prompt states the rule ("a choice made by hand always wins"), not the tested case ("after switching away and back").
- **Reachable without the real commit.** A check uses only names, paths and wording from the prompt or the untouched code. Commit tests often import a new helper or compare exact sentences: cut that from the copy in `hidden/`.

Setup and each check get five minutes. Tools under the home folder (nvm, pyenv, cargo) are invisible in the sandbox until their folder is in `readable` in `benchmark/config.json`.

## Prove them

A fresh sub-agent first judges every requirement by the rules above. It sees the prompts, checks, hidden files and untouched code, but not `solution.patch` or the history: knowing the answer hides what the prompt leaves out. Fix or drop what it finds.

Then run `bench validate` until it says every task is proven: requirements fail on the untouched code and pass twice on the real solution. Fix what it reports or swap the commit, but loosen a check only when it was wrong.

## One approval

Run `bench plan`, with `--prefer cost` here and in `bench run` when the user said cost matters more than speed. Show only this, in order:

- the tasks, one line each: kind, title, number of requirements, "made up" if so;
- how it searches: the two fastest (or cheapest) models at low effort, then one step up at a time until one reaches 90 points; with the likely and highest estimates;
- what setting up has cost;
- the limit you suggest: the likely estimate rounded up to the next $10, where the run pauses and you ask again. It is list price: a subscription without paid credits uses plan limits, not money;
- if paid credits are possible: the run stops when it hits them, unless allowed here;
- any project hooks `bench plan` names: they run outside the sandbox;
- if the repository is public (`gh repo view --json visibility`): committing `benchmark/` publishes the tasks.

Ask one question: start with this limit, change something, or don't start. After a change, prove and ask again; on a no, keep the draft. On a yes, run `bench run --limit <approved limit>` in the background, with `--allow-credits` only when the user allowed them, and follow [the run skill](../run/SKILL.md) from "While it runs".
