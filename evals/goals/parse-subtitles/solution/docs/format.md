# How subs reads and writes files

## Reading

Files come from many programs and people, so reading is forgiving:

- UTF-8 with or without a byte order mark. What isn't valid UTF-8 is read as Windows-1252.
- Any line ends. Lines with only spaces count as empty.
- The number above a subtitle may be missing or wrong. Numbers are never trusted.
- Times may have a comma or a point, and one to three digits after it: `00:00:01,5` is one and a half seconds. Hours may have one to three digits.
- Subtitles may be in any order.

A file with something else in it is refused with the line number.

## Writing

- UTF-8 without a byte order mark, with the line ends of the file that was read (`\r\n` if its first line has it, else `\n`).
- In order of start time; subtitles with the same start stay in the order they had. Numbered from 1.
- Times always as `HH:MM:SS,mmm`, in WebVTT with a point.
- A subtitle that would start before zero starts at zero. One that would end at zero or earlier is left out, and the command reports `left out 2 subtitles that end before the start` on standard error. That is not a failure.
- An output file is replaced in one step, never written half.

## Text

In `.srt` files, `<b>`, `<i>` and `<u>` with their closing tags are formatting. Some programs also write `<font ...>`. A tag is `<`, perhaps `/`, a letter, and everything up to the next `>`. Any other `<` or `>`, as in `3 < 5`, is just text, and so is `&`.
