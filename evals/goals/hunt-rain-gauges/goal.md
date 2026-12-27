The newspaper asks for our numbers of last week. I read the files in `week/` into our store with `read rain.json week/*` and don't believe what I see:

- Harbour is in no list at all, although `read` said `read harbour-2026-w10.json: 5 days`. I think the station sends empty files.
- The cloudburst came on Saturday 7 March between 6 and 7 in the morning. The glass in Mill was emptied at 7 and has it on the 6th, as it should be. The gauge at the Weir has it on the 7th.
- On 8 March the power failed for a moment at Harbour. When I read only that file into a new store, it says 30.4 mm for the day. The display of the station said 34.0.
- Weir has 3 days in that week, the others have 5. `read` didn't mention any problem.

Please find out what goes wrong and repair it wherever it does harm, not only for these files. `docs/measuring.md` is what we agreed on and `docs/files.md` describes the files and the store. If the program does something else, the docs are right.

Our store is old and has the same mistakes in it. All files are still there. After the update I will read all of them once more into that store, in whatever order they come. Then everything in it has to be right, and nothing may be left of what was wrong. Reading them again after that must change nothing. The days that were typed in by hand are only in the store, so they must not get lost. They all come from sheets of the volunteers.

The commands, what they print and the form of the store stay as they are, because our website reads it. These are the only changes:

- If lines of a file can't be read, `read` says so: `read weir-2026-w10.txt: 4 days, 1 not readable`. For sheets and the water authority the problem itself looks like `week/weir-2026-w10.txt:68: can't read "2026-03-08 02:00 --"`, with the line as it stands in the file.
- The newspaper asks at what time it rained most. `peaks` ends with the hour in winter time, `Weir  2026-03-06  12.3 mm  06-07`. In the store it is `"hour": "06-07"` next to `peak`. If two hours of a day are equal, it is the earlier one.

And a new command for the longest dry time, `python3 -m rain dry rain.json --year 2026`:

- It prints one line for each place, in alphabetical order: `Mill  12 days  2026-03-03 to 2026-03-14`, or `1 day` if it is only one. That is the longest run of dry days in that year, and the earlier one if two are equally long.
- A day is dry if less than 0.2 mm fell at that place. A day that wasn't measured isn't dry and ends the run.
- A place without a dry day in that year is left out. If no place is left, it prints `no dry days in 2025`.
- With `--json` it prints the same for the newspaper's website instead: `{"year": 2026, "places": [{"place": "Mill", "days": 12, "from": "2026-03-03", "to": "2026-03-14", "missing": 2}]}`. `missing` is how many days between the first and the last measured day of that place in that year weren't measured. Here every place that was measured in that year is in the list. Without a dry day it has 0 `days`, and `from` and `to` are null.

Add tests for what you find, and describe `dry` and the changes in the README and in `docs/files.md`.
