Our nightly traffic report gets killed because it runs out of memory. It reads all files into memory first, and a busy week has many millions of lines. Please change it so that memory no longer grows with the number of lines. A log with a million lines from a few hundred visitors has to stay below 100 MB.

The numbers and the layout must stay the same to the last character, for every log we can feed it today. `docs/counting.md` explains the counting. Our logs are not tidy: rotated files are passed in any order, several servers write into one file, and the newest `.gz` is sometimes still being written.

I also need a new option, `--by day`. It prints the same report once per day, in order of the date, each one under a line `== 2026-11-03 ==` and with an empty line between them.

- Days are UTC days. Days without requests are left out.
- A visit belongs to the day on which it starts, also when it goes on after midnight. All other numbers belong to the day of the request.
- Lines that can't be read belong to no day. If there are any, `unreadable lines` is left out of the daily reports and printed once at the very end, after an empty line.
- It works together with the other options, and the same memory limit holds.

Existing options and exit codes stay. Add tests and describe the option in the README.
