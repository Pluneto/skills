Our new lighting desk can do more than our cue sheets say. Please add version 2 of the format and a way to convert between the two. A sheet in version 2 looks like this:

    CUES 2
    title: The Winter Boat
    group wash = front, side-left

    # first act
    cue 1 at 0:00 fade 0
      house 100
      wash 50
    cue 2 at 1:30 "lights down"
      house 0
      wash +20
      front 90
    cue 2.5 after 4.5 fade 3.5
      out

- A cue has its number, then `at` and its time or `after` and seconds, then optionally `fade` and seconds, then optionally a note in double quotes. `after 4.5` means 4.5 seconds after the start of the cue before, so the first cue can't have it.
- Seconds for `after` and `fade` have at most one decimal and are at most 600. The time after `at` can have one decimal too: `1:32.5`.
- Changes follow on indented lines, one on each. A cue without changes is a problem on the line of the cue.
- A level can be `+20` or `-20`: that much more or less than before the cue.
- Groups are defined before the first cue and contain only lights. A group can't have the name of another group or of a light its sheet uses. A change of a group goes for all its lights, but a light named itself in the same cue follows its own line, wherever that stands.
- Comments have their own lines, indented or not.
- Everything else is as in version 1.

**All commands** work with both versions.

- `show` also prints `fade 3.5` between time and changes for a cue that has its own fade. Times of `after` cues are printed worked out. Changes are printed as written: `house 0, wash +20, front 90`.
- `add` gets `--fade SECONDS` and `--after SECONDS`, which replaces the time: `add FILE 2.6 "spot 50" --after 3`. For version 1 it refuses both.
- When `remove` takes away the cue before an `after` cue, or `add` puts one in between, the `after` cue gets `at` with the time it had.
- When `retime` moves a cue with `at`, the `after` cues behind it simply follow. `--from` an `after` cue gives that cue `at` with its new time.

**`convert FILE --to 2`** and `--to 1` rewrite the sheet. The old one is kept beside it as `<file>.v1` or `<file>.v2`. If that exists already, convert refuses.

- `-o OUT` writes the new sheet to OUT instead and leaves FILE alone. It refuses if OUT exists.
- If the sheet has that version already, it prints `already version 2`, writes nothing and exits 0.
- Title, comments and empty lines keep their places among the cues. Notes stay notes, but `"` in a note becomes `'` in version 2.
- Version 1 gets the worked-out lights and levels, in the order in which the lines name them. The lines of groups go away.
- Version 1 knows no fades and no parts of a second. If a cue has a fade that isn't the usual one of our desk, or doesn't start on a full second, `--to 1` changes nothing, prints `<file>:<line>: fade is lost` or `<file>:<line>: part of a second is lost` for each, and exits 1. With `--lossy` it converts anyway and drops the parts of seconds.
- A version 1 sheet in our usual spelling is the same after going to version 2 and back, byte for byte.

What docs/ says about lights and editing holds for both. Please write docs/format-2.md, and add tests.
