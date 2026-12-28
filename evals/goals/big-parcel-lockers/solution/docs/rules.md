# What we promised customers

## Days

A day is a calendar day at the wall, in the time zone from the data file. The day on which a
parcel arrives is day 0, at whatever hour. The next calendar day is day 1, and so on.

## Costs

- Collecting is free up to and including day 3.
- From day 4 on it costs 0.50 for each day after day 3, so 1.00 on day 5.
- It never costs more than 4.00.

## Time to collect

- Day 7 is the last day. A customer can have it moved once, by 1 to 7 days. The code works until midnight at the end of the last day.
- After the last day the parcel is expired and the code does not work any more. That is so
  from midnight on, whether the nightly job has run or not, and everywhere: at the door, in the
  office and for the courier.
- An expired parcel stays in its locker until the courier takes it out.

## Reminders

- The first reminder goes out on day 3, the final one on the day before the last day.
- If the nightly job did not run for a while, only the reminder that fits the day is sent. On
  day 4 or 5 that is still the first one. From the day before the last day on it is the final
  one. A first reminder that was skipped is not sent later on.
- When the last day is moved, there is a final reminder for the new last day, also if there was one before.
- Nobody gets the same reminder twice, however often the job runs.
- Who has collected the parcel gets no reminder.

## Lockers

A parcel goes into the smallest free locker it fits in, and of those into the one with the
lowest number. A locker is free when no parcel is waiting or expired in it. Broken lockers are
not used.
