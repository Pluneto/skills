The heating bills for 2025 are ready to be sent out, and I don't dare to. I split the costs of our house with this program and four things can't be right:

- Okafor lived in 2L until the end of March, in the coldest months. The bill says 2 kWh, and Reis, who moved in in May, is to pay for 12303. Since August 2024 that flat has one of the new meters. I think it is broken.
- `bills house --year 2025` has a bill for Berg in 1L. `bills house` doesn't, there the owner pays for that flat, although Berg has lived there since 2019.
- The bills of 2025 add up to 4999.79. The costs were 5000.75. Perhaps I typed one of the invoices wrong.
- In 1R Moreau moved out on 31 May and Lund moved in on 1 June. Still the owner is to pay for one day.

Please find out what is behind this and repair it wherever it does harm, not only in these four bills. `docs/rules.md` is what the tenants signed, so where the program does something else, the rules are right. That goes for everything the program prints or lets pass, not only for the bills.

The house folder stays as it is. I can't have the meters read again, and `docs/files.md` describes what other programs read. The commands and what they print keep their form.

The bills of 2023 and 2024 went out with these mistakes. So I need one new command, `python3 -m warm correct house --year 2024`:

- It compares the right bills with what was sent out last for that year. For everybody whose total is different it prints a line such as `2L  Okafor  1298.91 -> 1301.20  +2.29`. Somebody who was in the letter but gets no bill any more, or the other way round, counts with `0.00` on that side.
- The last line has the sums of both: `sum  4610.01 -> 4608.20  -1.81`.
- It keeps the right bills, all of them, in `issued/2024-2.json`. If that is there already it takes `2024-3.json`, and so on. What was sent out before is never changed.
- That file looks like `issued/2024.json`, with two additions for the program that writes the letters. Next to `year` it has `"corrects": "2024.json"`, the file it was compared with. Each bill has `difference`, a text with its sign such as `"+2.29"` or `"-0.79"`, and `"0.00"` if nothing changes.
- Next to it goes `issued/2024-2.csv` for the bank, with those who get money back. The first line is `flat;name;amount`, the others are like `2L;Okafor;0,79`, with a comma and without a sign. The owner is never in there, I don't send money to myself.
- If no total is different, it prints `nothing to correct` and writes nothing. So calling it twice does no harm.
- For a year that never went out it says `2024 was never issued` on standard error, with exit code 1.

Add tests for what you find, and describe `correct` in the README and in `docs/files.md`.
