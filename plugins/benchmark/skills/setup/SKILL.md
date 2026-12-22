---
name: setup
description: Build or refresh a benchmark of Claude models on this project's own tasks, then start it.
argument-hint: "optional: what kind of work matters most, --prefer speed or cost"
disable-model-invocation: true
---

# Set up the benchmark

Turn the project's real work into six tasks that are proven fair, get one approval, and start the run. Do everything up to the approval without questions; the user's time is that one screen.

`bench` below is `python3 <this skill's base directory>/../../scripts/bench.py`, run from the project's root (after any `cd` elsewhere, go back first). It owns the walls, the proof, the running and the scoring: never do those by hand, and never edit `benchmark/results.jsonl` or `benchmark/proof.json`.

## 1. Check the machine

Run `bench check`. It makes one small Haiku call that tries to get past the sandbox. When it fails, show its one-line fix and stop. Tell the user in one line that setting up costs a little, at most $5 at list price. When it says paid usage credits are POSSIBLE, or pauses because they are already in use, ask before going on (a yes is `bench check --allow-credits`), and again on the approval screen.

Done when it printed `ok`.

## 2. Find the kinds of work

**A refresh** (`benchmark/tasks/` holds active tasks): read them first. The aim is to add tasks for kinds of work that appeared since `setup_commit` in `benchmark/config.json` and retire tasks for work that stopped. Keep every other task.

Read the last 100 or so commits (`git log --no-merges --stat`) and run `bench requests`, which lists what the user asked Claude for in this project.

Requests show what matters; commits supply the tasks. They can hold private details: nothing from them is copied into a task.

Done when you can name two or three kinds of work, each with a share of recent commits, in words the user would use ("PowerShell checks", not "scripts").

## 3. Draft the tasks

Six active tasks in all, at least two per kind. For each, pick a commit that:

- does one thing a prompt can describe without the conversation around it;
- changed roughly 20 to 400 lines, with at least half of the six touching two or more files besides tests and changelogs;
- is recent, so a model is less likely to have seen it;
- works without the internet once its dependencies are installed.

Run `bench draft <id> <commit> --hidden <test files from that commit>`, then fill in `benchmark/tasks/<id>/task.json`:

- **`title`**, **`kind`**: the same words for every task of that kind.
- **`prompt`**: what a user would ask, in fresh words. It states every rule, name and file a requirement checks, and never says how the real commit did it. When the full test suite takes more than two minutes, or part of it can't run in a sandbox (tmux, containers, a browser, the internet), it says so and names what to run instead; a hanging suite otherwise decides the times.
- **`setup`**: the command that installs dependencies, or empty. It runs with internet access; everything after it runs without.
- **`regression`**: existing tests that pass before and after the change, as the smallest set that covers the area, under a minute. Join independent parts with `&&`. Empty only when the project has none.
- **`requirements`**: four to eight, each a separate thing that can be missed. `{"id", "text", "check"}` when a command can decide it: exit 0 means met, and it may run the hidden files. `{"id", "text"}` when only reading can: the judge decides from the diffs. Prefer commands. Each is false on the untouched code; behaviour that already worked belongs in `regression`. Leave out taste the prompt never asked for.
  - **Hard enough to tell models apart.** At most two requirements per task are the obvious case. The others are what a hurried developer misses although the prompt implies it: interplay with features that already exist, state that must survive, bad input, a failure halfway, the second time it runs. The commit's own tests list them. State the rule in the prompt ("a choice made by hand always wins"), not the case you test ("after switching away and back").
  - **Reachable without the real commit.** A check uses only names, paths and wording that the prompt gives or the untouched code has. Tests from a commit often import a new helper module or compare exact sentences: cut that from the copy in `hidden/`, and check behaviour instead.

Tools installed under the home folder (nvm, pyenv, cargo) are invisible inside the walls until their folder is listed in `readable` in `benchmark/config.json`; `bench validate` names the tool when that is why a command failed.

**Too little history** (fewer than six usable commits): make up the rest from the README, the plans and the code. Ask the user for one line about the work only when those don't show it. Per task: `git worktree add --detach ~/.cache/pluneto-benchmark/made-up HEAD`, build the solution with its tests there, commit it with `git -c user.name=benchmark -c user.email=benchmark@localhost commit`, run `bench draft <id> <that commit> --hidden <its tests>` from the project, set `"made_up": true`, then `git worktree remove --force` that folder. In a refresh, retire made-up tasks first.

**Retiring:** set `"status": "retired"`. An active task that has results is never edited: retire it and draft a new id.

Done when six tasks are active and each field above is filled.

## 4. Prove them

1. Give a fresh sub-agent the prompts, requirements, checks and hidden files, and access to the untouched code but not to `solution.patch` or the history. It answers for each requirement: does it follow from the prompt? Does its check, or a hidden file it imports, need a name, path or exact wording that neither the prompt nor the untouched code gives? Does the prompt name the very case that is tested? Fix what it finds, or drop the requirement.
2. Run `bench validate`. It runs each task's requirements on the untouched code, where all must fail, and twice on the real solution, where all must pass. Fix what it reports or swap the commit. Loosen a check only when it was wrong, never to make a task pass.

Done when `bench validate` says every task is proven.

## 5. One approval

Speed decides between equally good setups unless the user gave `--prefer cost` or said that cost matters more; then add `--prefer cost` to `bench plan` and `bench run`. Run `bench plan`. Then show, in this order and nothing more:

- the tasks, one line each: kind, title, number of requirements, "made up" where it is;
- how it searches: the two fastest models at low effort first (the two cheapest with `--prefer cost`), one step up at a time only while nothing reaches 90 points, then repeats of the winner; with both of `bench plan`'s estimates, the likely one and the highest;
- what checking and proving cost so far;
- the limit you suggest: the likely estimate rounded up to the next $10. When the search has to go further, it pauses there and you ask again. Say it is list price: on a subscription without paid credits it uses up the plan's limits, not money;
- when `bench check` said paid credits are possible: that the run stops as soon as an answer shows it used them, unless the user allows them here;
- project hooks that will run outside the sandbox, when `bench plan` named any;
- when the repository is public (`gh repo view --json visibility`), that committing `benchmark/` publishes the tasks.

Ask one question: start with this limit, change something, or don't start. On a change, do it, prove again and ask again. On a no, keep the draft and stop.

Done when the user has answered with a start or a no.

## 6. Start

Run `bench run --limit <the approved limit>` in the background, with `--allow-credits` only when the user said yes to paid credits. Then follow [the run skill](../run/SKILL.md) from its step 3.

Done when that skill's report is given.
