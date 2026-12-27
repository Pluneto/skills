# cues

Reads and edits the lighting cue sheets of a small touring theatre. Python 3 standard library only.

    python3 -m cues check FILE ...
    python3 -m cues show FILE
    python3 -m cues state FILE 2.5
    python3 -m cues add FILE 2.5 1:45 "spot 50, front 20" [--note "she enters"]
    python3 -m cues add FILE 2.6 "spot 50" --after 3 [--fade 1.5]
    python3 -m cues remove FILE 2.5
    python3 -m cues retime FILE +10 [--from 2]
    python3 -m cues lights FILE
    python3 -m cues compare FILE OTHER
    python3 -m cues convert FILE --to 1|2 [-o OUT] [--lossy]

- `check` prints every problem as `<file>:<line>: <problem>`.
- `show` prints one line for each cue: number, time, changes and note.
- `state` prints which lights are on once a cue is done, one per line, sorted by name.
- `retime` moves cues by some seconds, `+10` later or `-10` earlier, all of them or from one cue on.
- `lights` prints for each light in how many cues it is named and the highest level it gets.
- `compare` prints the cues that differ between two sheets: missing ones, another time, or other lights once the cue
  is done. It exits with 1 if there are any.
- `convert` rewrites a sheet in the other version and keeps the old one as `<file>.v1` or `<file>.v2`, or writes to
  OUT. It refuses to lose fades or parts of a second, unless `--lossy` is given.

Exit codes: 0 fine, 1 refused or problems found, 2 wrong command line. Messages that don't belong to a line of a
sheet go to stderr as `cues: <message>`.

- [docs/format-1.md](docs/format-1.md): how a sheet is written
- [docs/format-2.md](docs/format-2.md): version 2, with fades, groups and cues that follow by themselves
- [docs/stage.md](docs/stage.md): what the lights do
- [docs/editing.md](docs/editing.md): what our commands may do to a sheet

The sheets we play from are in `sheets/`.

Tests: `python3 -m unittest`
