# nightly

A queue for commands that have to run in the night, on one machine. Linux, Python 3, standard library only.

    python3 -m nightly --db nightly.db add --name "import orders" -- python3 import.py --all
    python3 -m nightly --db nightly.db work --drain

| Command | What it does |
|---|---|
| `add [--name NAME] -- COMMAND...` | puts a command in the queue and prints its id, only the id. It runs in the folder where `add` was called, with `JOB_ID` in its environment |
| `work` | runs jobs, the oldest one that can start first, and keeps waiting for new ones |
| `work --drain` | the same, but stops as soon as no job is `queued` or `running` any more |
| `list` | one line per job, by id: id, status and name with a tab in between |
| `show ID` | one JSON object with `id`, `name`, `command`, `status`, `exit_code`, `added_at`, `started_at`, `finished_at` |
| `log ID` | everything the job wrote to its output and error output, in the order it was written. Nothing is ever thrown away |

A job is `queued`, `running`, `done` (exit code 0) or `failed`. `exit_code` is the one of the last run that ended by
itself, minus the signal number if a signal ended it. Times are Unix seconds, `null` when it didn't happen.

Exit codes of the tool: 0 is fine, 1 is refused, 2 is wrong use or an unknown job. Messages about problems go to the
error output. `work` exits with 0, also when jobs fail.

- `nightly/__main__.py`: the command line
- `nightly/queue.py`: jobs in SQLite
- `nightly/worker.py`: runs them

We stop all workers before we install a new version. Tests: `python3 -m unittest`.
