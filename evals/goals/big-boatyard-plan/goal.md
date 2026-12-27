Our plan looks nice but doesn't match the yard: people are away, two hands aren't enough, the slip is taken. The job file and the plan need this:

**Away.** Somebody in the crew can have `"away"`, a list of days (`"2026-03-04"`), days in a row with both ends (`"2026-03-10/2026-03-13"`) and hours of a day (`"2026-03-05 08-12"`). Being away interrupts a job the way a night does. `load` takes these hours off the hours somebody is there.

**Together.** A job with `"people": 2` is done by two people with the skill, during the same hours; an hour in which one of them is away is a break for all. Of all groups that could do it, the one that is finished first gets it. If several are, compare their members in the order of the crew list: the group with the earlier first member wins, then the one with the earlier second, and so on. `"who": "Ada"` or `"who": ["Ada", "Ben"]` names people who have to be among them. Wherever we print who does a job, it is all names in the order of the crew list, joined by a comma and a space, on the wall screen too.

**Places.** `"places": {"slip": 1, "hall": 2}` at the top of the file says how many boats fit where. A job with `"place": "slip"` takes up the place from its first hour to its last, with all nights, weekends and other breaks in between. Jobs on the same boat share the place.

**Drying.** After a job with `"dry": 12`, the jobs that wait for it can start 12 hours after its end at the earliest. Every hour counts, also at night and on Sundays. Whether the job itself is late has nothing to do with drying.

**Fixed.** A job with `"fixed": "2026-03-05 10"` starts at exactly that hour. Fixed jobs are planned before all others, among themselves in the usual order. When that start isn't possible, because of the hours, the people, the place, `--from` or because something in its `after` isn't over and dry by then, there is no plan: exit code 1, nothing on standard output, and `FILE: job ID: message` on standard error.

**Progress.** `"done": true` means the job is over: it is in no plan and no list, and what waits for it can start at once, dry or not. `"left": 3` means that only 3 of its hours are still to do. `--from` takes an hour as well, `--from "2026-03-04 11"`, and `make_plan` a `datetime`; nothing starts before it. In the JSON, `from` is then `2026-03-04 11`.

**Boats.** A new command `boats FILE --from DAY` prints when each boat can leave, in alphabetical order: `Merle: ready Fri 6 Mar 14:00`, when all its jobs are over and dry, or `Merle: done` when they are all done already.

`check` has to find what can't be right:

- a `place` that isn't in `places`
- `people` when fewer have the skill
- `who` with more names than `people`, with somebody who isn't in the crew or who lacks the skill
- `left` that is more than `hours`
- `away`, `people`, `dry`, `left` or `fixed` that can't be read; `dry` can be 0, `people` and `left` can't

For somebody's `away` the line is `FILE: person Ada: message`.

Files without any of this must give the same plan as today, down to the last character, and what the docs say still goes. The new keys work in files of the older form too. Please add tests and bring README and docs up to date.
