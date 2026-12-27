The city wants our numbers for the last years, and I no longer trust the reports of our animal shelter. What I found when I compared them with the book in the office:

1. `year 2024` says that 27 animals were adopted. In the book we have 34.
2. Mina, a cat, has been with us since August 2023. I give her food every morning, and `house` doesn't list her.
3. The card of Rex, 2025/D-014, has an operation on it that he never had. That was a dog called Bruno, the year before.
4. Our costs fell to a small part from 2022 to 2023. The vet did not become cheaper.
5. In 2020 we had some very large bills, and the total of that year is lower than two of them together.
6. In November I corrected a bill of 2023. `kinds 2023` has the new amount, `year 2023` still has the old one.

For 5 I suspect that the file is damaged, and for 1 that somebody forgot to fill in the adoptions. Please find the real causes and fix them wherever they do harm, not only in these six places. `docs/rules.md` and `docs/data.md` say how we count and what is in the files, and they are right where the program does something else.

The files of all years stay as they are, the office works with them every day. The folder `cache` is full of numbers from the current version, and nobody should have to delete it first. The reports have to be right when somebody has just corrected a file, whichever year it belongs to.

The city pays us for the nights of the animals, and its periods are not calendar years. For that I need a new report, `python3 -m shelter DATA city 2022-10-01 2023-03-31`. Both days belong to the period. The city reads it with a program, so the form matters:

    period;01.10.2022-31.03.2023
    kind;animals;nights;costs;per night;still here
    DOG;14;902;2110,55;2,340;yes
    CAT;9;610;820,10;1,344;no
    TOTAL;23;1512;2930,65;1,938;yes
    left out;2

- There is a line for each kind with animals or costs in the period, the one with the most nights first. `TOTAL` is always there.
- `animals` are those who spent at least one night of the period here, and `nights` are only the nights that begin on a day of the period, by the same rules as in the other reports.
- `costs` are the bills with a day in the period that belong to an animal of that kind, also when it had left already. The city does not pay general costs, so leave them out.
- `per night` is costs divided by nights with three decimals, or `-` without nights.
- `still here` is `yes` when at least one of the counted animals is in the house today, else `no`.
- `left out` is the number of rows in our files that could not be used. They are named on standard error too, as in the other reports.
- When the second day is before the first, it prints only a message on standard error and ends with exit code 3.

With `--animals` at the end it prints a line for each of the counted animals instead, and nothing else: full number with a hyphen, name, first and last night in the period, and nights. They are sorted by the first night.

    2022-D-014;Rex;01.10.2022;30.11.2022;61

All other commands keep their arguments and the form of their output. Please add tests for what you find, and bring the docs up to date.
