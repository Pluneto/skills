The sensor logs of our greenhouse fill the card. Please add `archive --before DATE`, which moves all readings from before that day out of the logs into compressed files.

- For each sensor and month there is one file, `archive/<sensor>/<YYYY-MM>.log.gz` in the data folder, with the lines as they were in the log. A month that was archived in part before gets the new lines added.
- Nobody should notice: every other command prints and does the same as if nothing had been archived, also for readings that come in late or are corrected after their month was archived.
- The sensors go on recording while the archiving runs, and people look at readings meanwhile. No reading may get lost, and none may be missing from what they see, not even for a moment.
- The power fails often. Whenever that happens, all readings must still be there afterwards, and running `archive` again must finish the job.
- It prints `<sensor>: <number> archived` for each sensor that had something to move, sorted by name, where the number is the lines moved. `DATE` is like `2026-03-01`, anything else is a wrong command line.

docs/data.md describes the data, and stays true. Add tests and update the docs.
