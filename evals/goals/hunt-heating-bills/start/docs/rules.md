# How the costs are split

## Who pays

- Everybody who rents a flat gets a bill for the days they rent it. The first and the last day of a tenancy both belong to it, and so do the first and the last day of a heating year. Two people can't rent a flat on the same day.
- The owner pays for the days on which nobody rents a flat, in one line `(owner)` for each flat that has such days.

## How much

- 30 percent of the costs go by area. The part of a flat goes by days to those who rented it.
- 70 percent go by the heat that was used.
- We calculate exactly from beginning to end. Only the totals are rounded to cents, and all of them together are exactly the costs: first every total is cut to whole cents, then the cents that are missing go one by one to those from whom most was cut. If that is equal, to the one who comes first in the list.
- The list is in the order of the flats in `house.json`, in each flat by time, and the owner last.

## Heat

- Meters are read in the evening. So the heat of a day is the reading of that evening minus the reading of the evening before, and the heat of a year begins with the reading of the last evening of the old year.
- If nobody read a meter on a day we need, the heat between the reading before and the reading after is spread evenly over the days between them.
- When a meter is replaced, the old one gets a last reading and the new one a first reading on that evening. Both count.
- Old meters show kWh. The new ones show MWh, `"unit": "MWh"` in `house.json`. 1 MWh is 1000 kWh. Everything we print is in kWh.
- Heat is shown in whole kWh, half up.

## What can't be right

- A meter that goes backwards.
- More than 200 kWh a day between two readings. Then somebody forgot a comma.
- Two tenancies on the same day.
