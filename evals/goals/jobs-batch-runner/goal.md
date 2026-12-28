We run our nightly imports and reports with this tool. One worker is too slow now, and after a crash a job stays `running` for ever. Make it fit for several workers.

- Any number of `work` processes can run side by side. A job never runs twice at the same time.
- `work --lease SECONDS` (default 60): a worker that gives no sign of life for that long counts as dead. Another worker runs its job again, after stopping whatever is left of the old run. After the third lost run the job is `failed`. A job may take far longer than the lease.
- `add --retries N --retry-wait SECONDS` (defaults 0 and 60): when the command fails it is tried again up to N times, each time after that wait, while other jobs go ahead. `show` gets `tries`: how often the job was started.
- `add --after ID` (repeatable): the job starts only when those are `done`. If one ends any other way the job becomes `skipped`, and so do the jobs waiting for it.
- `cancel ID`: a queued job becomes `cancelled`; a running one too, and its processes are stopped, children too, within a few seconds. A job that has ended is refused.
- On SIGTERM a worker finishes its current job, starts no other and exits with 0.

Databases we have, with stuck jobs in them, must work without repairs, and our scripts depend on what the README says. Standard library only, with tests.
