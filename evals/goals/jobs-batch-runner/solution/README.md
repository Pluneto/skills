# nightly

A queue for commands that have to run in the night, on one machine. Linux, Python 3, standard library only.

    python3 -m nightly --db nightly.db add --name "import orders" -- python3 import.py --all
    python3 -m nightly --db nightly.db work --drain

| Command | What it does |
|---|---|
| `add [--name NAME] -- COMMAND...` | puts a command in the queue and prints its id, only the id. It runs in the folder where `add` was called, with `JOB_ID` in its environment |
| `add --retries N --retry-wait SECONDS` | a command that fails is tried again up to N times (0), each time after a wait (60) |
| `add --after ID` | the job starts when job ID is `done`; can be given more than once |
| `cancel ID` | cancels a queued job, or stops a running one with all its processes. Refused when the job has ended |
| `work` | runs jobs, the oldest one that can start first, and keeps waiting for new ones |
| `work --drain` | the same, but stops as soon as no job is `queued` or `running` any more |
| `work --lease SECONDS` | a worker that gives no sign of life for this long (60) counts as dead, and its job is run again |
| `list` | one line per job, by id: id, status and name with a tab in between |
| `show ID` | one JSON object with `id`, `name`, `command`, `status`, `exit_code`, `added_at`, `started_at`, `finished_at`, `tries` |
| `log ID` | everything the job wrote to its output and error output, in the order it was written. Nothing is ever thrown away |

Any number of workers can run side by side. SIGTERM lets a worker finish its job and then stop.

A job is `queued`, `running`, `done` (exit code 0), `failed`, `cancelled`, or `skipped` because a job it waits for
didn't end as `done`. A job that waits for its next try is `queued`. A job that lost its worker three times is
`failed`. `exit_code` is the one of the last run that ended by
itself, minus the signal number if a signal ended it. Times are Unix seconds, `null` when it didn't happen.

Exit codes of the tool: 0 is fine, 1 is refused, 2 is wrong use or an unknown job. Messages about problems go to the
error output. `work` exits with 0, also when jobs fail.

- `nightly/__main__.py`: the command line
- `nightly/queue.py`: jobs in SQLite
- `nightly/worker.py`: runs them
- `nightly/processes.py`: finds and stops the processes of a run

We stop all workers before we install a new version. Tests: `python3 -m unittest`.
