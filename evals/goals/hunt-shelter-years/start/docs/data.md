# The files

    animals-2025.csv    number, name, kind, arrived, left, how
    costs-2025.csv      day, number, what, amount

There is a file of each sort for every year.

- `animals-2025.csv` has the animals that arrived in 2025. When one leaves, the office fills in `left` and `how` in
  that row, also when that is years later. `how` is `adopted`, `owner` (it was fetched by its owner) or `died`.
- `costs-2025.csv` has the bills that were entered in 2025. In January those are often bills of December.
- `number` in the costs is the number of an animal, or empty. With a year, `2023/C-031`, it is that animal. Without
  one, `C-031`, it is the last animal with this number that had arrived by the day of the bill.
- `amount` is in the money of the day of the bill, kuna until 2022-12-31 and euros after that.

## Two forms

The files until 2020 come from our first program. They have semicolons between the fields, days such as `5.3.2019`,
and amounts such as `85,50`, `1.250,00` or `1.250`: the point separates thousands and the comma the cents.
The files from 2021 on have commas between the fields, days such as `2021-03-05` and amounts such as `1250.00`.

The office corrects files of all years when it finds a mistake.

## cache

`cache/2024.json` in the same folder keeps the numbers of a year, because our first computer was slow. A report always
shows what is in the files. The folder can be deleted at any time.
