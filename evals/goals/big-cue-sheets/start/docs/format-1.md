# Cue sheets, version 1

```
CUES 1
title: The Winter Boat

# first act
1  0:00  house 100
2  1:30  house 0, front 80  # lights down
2.5  1:45  spot 50
9  12:10  out
```

- The first line is `CUES 1`. Sheets from before 2022 start without it, with the title or the first cue.
- `title: ` is there at most once, before the first cue.
- A cue is its number, its time and its changes, with spaces between them. Behind that there can be a note, after a
  `#` with a space in front of it.
- Numbers go up from cue to cue. They are at most 999.9 and have at most one decimal, so that a cue still fits in
  between.
- The time is minutes and seconds since the start of the show. It never goes back, but two cues can have the same.
- Changes are separated by commas: the name of a light and its level from 0 to 100. Sheets from before 2022 write
  `80%`. `out` alone turns everything off.
- Names of lights are small letters, digits and `-`, and start with a letter. A light is named once in a cue. No light
  is called `out`.
- Lines that start with `#` are comments. Empty lines mean nothing.
- When a file `lights.txt` is in the folder of the sheet, it has the names of our lights, one per line. Any other
  name in a sheet is a problem then.
