# How the plan is made

The crew trusts the plan because they can work it out by hand. These rules leave nothing to chance, and the same file gives the same plan every time.

## Time

- Time is counted in whole hours. The yard works from Monday to Friday during its `hours`, but not on `closed` days.
- Nothing starts before the day given with `--from`.

## Order

1. Jobs with a lower `rank` go first. Without a `rank` it is 5.
2. Of the same rank, the one that is due first goes first. Jobs without `due` come after those with one.
3. Then by `id`, in alphabetical order.
4. A job is only planned once all jobs in its `after` have been planned. The next job is always the first one in this order that can be planned.

## Who and when

- A person does one job at a time and needs the job's `skill`.
- A job is done in one go. Nights, weekends and closed days interrupt it; another job never does.
- A job starts after all jobs in its `after` have ended.
- For each person who could do it, look for the earliest time that fits. It can lie between two jobs that are planned already. The person who would be finished first gets the job, and of several the one who comes first in the `crew` list.
- What has been planned is not moved again for the sake of a later job.

A job is late if its last hour is after its `due` day.
