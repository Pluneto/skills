Since the clocks changed at the end of October our timetable is wrong. Pottery is a Tuesday class at 18:00. In September and October the agenda showed 18:00, but from the first week of November it says 17:00, and the calendar file we send to members has the same wrong hour. I suspect the time zone on the new server is set up wrong, because we moved servers that same week, but the hosting people say the machine is fine.

Our branch in New York has another problem that may or may not be connected. Their Monday life drawing class starts at 20:30. They cancelled one evening with `cancel`, the program answered that it was cancelled, and it is still on the agenda. Cancelling the morning classes works.

Please find out what is really going on and fix it wherever it does harm, not only in these two places. Things to keep in mind:

- Both branches have timetable files full of courses, cancellations and moves made with the current version. They must simply work after the update, without anyone entering anything again. We will not run a conversion.
- The door display reads the same file, so the file format in `docs/file-format.md` has to stay as it is.
- The rules in `docs/rules.md` are what we promised teachers and members. If the program does something else today, the rules win.
- Commands and their output stay the same.

Add tests for what you fix.
