# Made-up tasks

Take the kinds of work from the README, the plans and the code. Ask the user for one line about the work only when those don't show it. Per task:

1. `git worktree add --detach ~/.cache/pluneto-benchmark/made-up HEAD`
2. Build the solution with its tests there, and commit it with `git -c user.name=benchmark -c user.email=benchmark@localhost commit`.
3. From the project: `bench draft <id> <that commit> --hidden <its tests>`, then set `"made_up": true` in its `task.json`.
4. `git worktree remove --force ~/.cache/pluneto-benchmark/made-up`

In a refresh, retire made-up tasks first.
