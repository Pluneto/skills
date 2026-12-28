Our workshop clock can now export what people stamped, and I still add up the month by hand. Please add an import, a monthly report and locked months.

**Import.** `import FILE [--dry-run]` reads the export. It is separated by semicolons and its first line is `badge;job;in;out;break`; a file that starts differently is refused with exit 1. Times look like `02.03.2026 07:58`. The break is in minutes and can be empty.

- Each row becomes an entry with the note `clock`. It counts the time from in to out without the break.
- Work past midnight becomes two entries, one for each day. The break comes off the longer one, or the first if both are the same.
- A row is rejected for the first of these reasons that fits: `unknown badge`, `unknown job`, `bad time` (unreadable, or out is not after in), `bad break` (not a whole number, or not shorter than the entry it comes off), `too long` (more than 16 hours in all, without the break), `future`, `job closed`, `month locked`. A row over midnight is taken completely or not at all.
- The other rows are imported anyway. Rejected rows go to `<FILE>.rejected`: the same columns and text, and a last column `reason`. If nothing was rejected, there is no such file afterwards.
- A stamp, meaning badge and in time, is imported only once, even if I changed or dropped its entry since. Its row then counts as known, whatever else is in it. A rejected stamp can still be imported later.
- It prints `imported 5, known 2, rejected 1`, counting rows, and exits 3 if any was rejected. `--dry-run` prints and exits the same, but writes nothing.

**Report.** `report 2026-03 [--csv FILE]` prints:

    2026-03
    Café Blau  4:30  202.50
      B12 Oven door  4:30  202.50
        Ada  3:00  135.00
        Bo  1:30  67.50
    total  4:30  202.50

- Customers and people are sorted by name, jobs by code. Only those with hours in that month appear.
- Internal jobs come after all customers, under a line `internal` in place of the customer, with `-` for every amount. Their hours count in the total.
- A job line ends in `  over budget` if all hours of the job up to the end of that month are more than its budget.
- A month without hours has just the first line and the total.
- `--csv` also writes the lines of the people to a file with the columns `month`, `customer`, `job` (the code), `person`, `hours` (like 4.5 hours, with two decimals) and `amount`. For internal jobs, customer and amount are empty.

**Locked months.** `lock 2026-03` closes a month. It is refused if the month isn't over yet or is locked already.

- As long as a month is locked, no command can add, change or remove hours in it, or move hours into it or out of it. They exit 1 with `shoptime: 2026-03 is locked`.
- The report of a locked month stays exactly as it was when I locked it, the CSV too, whatever happens later to rates, names, titles or budgets.
- `unlock 2026-03` opens a month again, but only the latest of the locked ones. Then its report is up to date again.
- `months` lists every month that has hours or is locked, oldest first, as `2026-03  locked` or `2026-03  open`.

What docs/ says about our data, rules and output holds for all of this. Our data goes back to 2023. Please add tests and update the docs.
