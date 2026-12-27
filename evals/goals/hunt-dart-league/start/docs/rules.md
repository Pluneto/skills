# How the league counts

## Seasons and days

- The league lives in one time zone, `zone` in `league.json`. The day of a match is the day on the clock in the pub when it starts. A match that starts at 23:30 belongs to that evening, one that starts at 00:15 to the new day.
- A season runs from 1 August to 31 July and is called by the year in which it ends: 1 August 2025 is in season 2026.
- Every team plays every other team twice in a season, once at home and once away. So the same two teams meet at the same place once per season, and again in the next.

## Tables

- A win is 2 points, a draw 1. The team that won more legs wins the match.
- The order is: points, then the difference of legs, then the average of the team, then the name.
- All teams are in the table, also those that haven't played yet.

## Averages

- The average is what somebody scores with three darts: all points of the season divided by all darts of the season, times 3. The average of a team counts all points and darts of its players.
- We calculate exactly and compare exact averages. Only what is shown is rounded to two decimals, half up: 60.225 is shown as 60.23. Without darts the average is 0.
- The ranking of the players has everybody with at least 90 darts in the season, best average first, then by name. A player is a name in a team: two people called Sam Lund in two teams are two players.
