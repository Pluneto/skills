# Rules

## Hours

- We count in steps of 5 minutes. A step that was begun counts, so 1:31 is entered as 1:35. This goes for every
  entry, however it gets in.
- An entry has at least 5 minutes and at most 16 hours.
- Nobody works in the future. An entry can be for today at the latest.
- A job takes hours up to and including the day it was closed on.
- Upper and lower case make no difference in the names of people and in job codes. We print them as they were added.

## Money

- The rate of a job counts, if it has one. Otherwise it is the rate the person has on the day of the work. Before
  the first `from`, the first rate counts.
- Amounts are rounded to a cent once for each person and job, not for each entry. Half a cent goes up.
- Every sum is the sum of the amounts that are printed, so that customers can check it.
- Internal jobs cost nobody anything, even if somebody gave them a rate.

## The clock

- A stamp is badge and in time. It is imported once, whatever happened to its entry since.
- Work past midnight is one entry for each day. The break comes off the longer one, or the first if both are the same.

## Locked months

- Nothing can add, change or remove hours in a locked month, or move them into it or out of it.
- Its report stays as it was when it was locked. Only the latest locked month can be unlocked.
