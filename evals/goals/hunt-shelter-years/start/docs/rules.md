# How we count

## Animals

- Every animal gets a number when it arrives, such as `D-014`. The numbers start again every year, so the full
  number is `2025/D-014`, with the year in which the animal arrived.
- `arrived` counts who arrived in the year. `adopted`, `owner` and `died` count who left in the year, whenever
  they arrived.
- An animal is in the house on a day when it arrived on that day or before and has not left yet. On the day on
  which it leaves it is not in the house any more.
- `house` in the year report counts who was in the house on 31 December, or is today when the year is not over.

## Nights and stays

- A night belongs to the day on which it begins. Who arrives on 10 March and leaves on 12 March was here for the
  nights of 10 and 11 March.
- Each year counts its own nights: somebody who is here from December to February has nights in both years.
- Nights that have not begun are not counted. Tonight counts from tomorrow on.
- `stay` is the average number of nights of the animals that left in the year, their whole stay, with one
  decimal. When nobody left it is `-`.

## Costs

- A bill belongs to the year of its date.
- All reports are in euros. Until the end of 2022 we paid in kuna, and those bills are converted: 7.53450 kuna
  are one euro. Each bill is rounded to a cent, half a cent up, and then they are added.
- What was paid for an animal belongs to that animal and its kind. Bills without a number are general costs.

## Rows that are wrong

No row is left out in silence. When a row can't be used, because a day or an amount can't be read or because
there is no such animal, the report is made without it. Every such row is named on standard error with the file and
the line, `costs-2021.csv line 14: ...`, and the exit code is 1. This holds for each report, whichever
file the row is in. The first line of a file is line 1.
