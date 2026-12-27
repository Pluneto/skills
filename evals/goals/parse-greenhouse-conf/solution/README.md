# conf

Reads and changes the settings of our greenhouse controllers.

    python3 -m conf get examples/house.conf north.temp_min
    python3 -m conf list examples/house.conf
    python3 -m conf check examples/house.conf
    python3 -m unittest

| Command | What |
|---|---|
| `get FILE KEY` | prints one value; exit code 1 if it isn't set |
| `list FILE` | prints all settings as `key = value`, in the order they first appear; with `--origin` each line starts with `FILE:LINE: ` |
| `set FILE KEY VALUE` | changes one value and nothing else in the file; refuses what `check` would complain about |
| `unset FILE KEY` | removes a setting; refuses if an included file sets it too |
| `check FILE` | prints `FILE:LINE: message` for every value that makes no sense; exit code 1 if there are any |

Exit codes: 0 fine, 1 not set or a problem in a file, 2 wrong use of the command. Problems go to standard error, except for the list `check` prints.

`set` and `unset` change FILE only, never a file it includes. If an included file would win over the changed line, `set` adds a new one after the `include`.

The files are described in [docs/format.md](docs/format.md).

## On the controllers

- `/etc/greenhouse.conf` is a symbolic link to a file on the data partition, and has to stay one. Its permissions matter too: only the `greenhouse` group may read it.
- Power cuts happen. No program may leave a half-written settings file behind.
- The web panel, the nightly job and people all call `conf`, sometimes in the same second.
- People write long comments into the files and line things up by hand. They get angry when a program tidies that up.
