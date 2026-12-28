# shelter

Reports for an animal shelter, made from the CSV files that the office keeps. The files of all years are in one
folder.

    python3 -m shelter DATA year 2025
    python3 -m shelter DATA years
    python3 -m shelter DATA kinds 2025
    python3 -m shelter DATA purposes 2025
    python3 -m shelter DATA long 180
    python3 -m shelter DATA house [2025-12-01]
    python3 -m shelter DATA animal 2025/D-014
    python3 -m shelter DATA city 2022-10-01 2023-03-31 [--animals]

`year` compares a year with the one before it. The first number is the year, the second the year before:

    arrived  41  38
    adopted  30  27
    owner  6  5
    died  2  4
    house  12  9
    nights  4210  3904
    stay  34.5  41.0
    costs  12345.60  11020.15

`years` prints a line for each year, from the first one with a file until this year:

    2024  arrived 38  adopted 27  nights 3904  costs 11020.15

`kinds` prints a line for each kind that was in the house or cost something in the year, sorted by name, and
then the costs that belong to no animal:

    cat  arrived 20  nights 2100  costs 5400.00
    dog  arrived 21  nights 2110  costs 6045.60
    general  900.00

`purposes` prints what the money of a year went to, by the word in the column `what`, sorted by that word:

    food  480.40
    vaccination  112.00

`long` prints who is in the house today and has been here for at least so many nights, the longest first:

    2023/C-031  Mina  cat  842 nights

`house` prints who is in the house on a day, or today, by the day on which they came:

    2023/C-031  Mina  cat  since 2023-08-14

`animal` prints one animal. While it is in the house it is `left -`:

    2025/D-014  Rex  dog  arrived 2025-03-01  left 2025-04-02 adopted  nights 32  costs 210.50

`city` prints the nights of a period for the program of the city, both days included. The kind with the most nights comes
first, general costs are left out, `still here` is about the counted animals, and `left out` is the number of rows that could not be used:

    period;01.10.2022-31.03.2023
    kind;animals;nights;costs;per night;still here
    DOG;14;902;2110,55;2,340;yes
    CAT;9;610;820,10;1,344;no
    TOTAL;23;1512;2930,65;1,938;yes
    left out;2

With `--animals` it prints a line for each counted animal, with its first and last night in the period:

    2022-D-014;Rex;01.10.2022;30.11.2022;61

When the second day is before the first, the exit code is 3.

Rows that can't be used are named on standard error, and the exit code is 1. A mistake in the command is printed on standard error, with exit code 2.

- `docs/rules.md`: how we count
- `docs/data.md`: the files

`SHELTER_TODAY` can hold a day such as `2025-12-03`, for tests and for trying things out. `example/` has a small
folder with files to look at.

Tests: `python3 -m unittest`
