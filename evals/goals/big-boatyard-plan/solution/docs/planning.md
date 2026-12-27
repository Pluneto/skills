# How the plan is made

The crew trusts the plan because they can work it out by hand. These rules leave nothing to chance, and the same file gives the same plan every time.

## Time

- Time is counted in whole hours. The yard works from Monday to Friday during its `hours`, but not on `closed` days.
- Somebody who is `away` is not there; for the plan that is like a night.
- Nothing starts before the day, or the day and hour, given with `--from`.

## Order

Jobs that are `done` are left out. Jobs with a `fixed` start are planned first, whatever they wait for. If one can't start then, or something it waits for isn't over and dry, there is no plan.

1. Jobs with a lower `rank` go first. Without a `rank` it is 5.
2. Of the same rank, the one that is due first goes first. Jobs without `due` come after those with one.
3. Then by `id`, in alphabetical order.
4. A job is only planned once all jobs in its `after` have been planned. The next job is always the first one in this order that can be planned.

## Who and when

- A person does one job at a time and needs the job's `skill`.
- A job is done in one go. Nights, weekends and closed days interrupt it; another job never does.
- A job starts after all jobs in its `after` have ended.
- For each person who could do it, look for the earliest time that fits. It can lie between two jobs that are planned already. The person who would be finished first gets the job, and of several the one who comes first in the `crew` list.
- A job for several `people` is done by a group during the same hours. An hour in which one of them is away is a break for all. The group that is finished first gets it, and of several the one whose members come first in the `crew` list. Everybody in `who` is in the group.
- A job at a `place` takes it up from its first to its last hour, breaks included. Jobs on one boat share it.
- What waits for a job with `dry` starts that many hours after its end, counting every hour.
- What has been planned is not moved again for the sake of a later job.

A job is late if its last hour is after its `due` day.
